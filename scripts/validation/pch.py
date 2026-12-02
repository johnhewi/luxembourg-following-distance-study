#!/usr/bin/env python3
"""Match PCH station coordinates to SUMO lanes and compare observed morning traffic."""
import argparse
import csv
from datetime import date, timedelta
import hashlib
import math
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import xml.etree.ElementTree as ET
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
ARCHIVES = {
    2016: (
        "20190618-153935",
        "0151c976e59995d1179dad9780f7b61833dde1e1a399ed60adf2e62e933afe71",
    ),
    2017: (
        "20190618-154034",
        "f37d76d1318702f26bc43eac21ab74ff322b3eaadcaccfe2f1ffbc7f899e93b1",
    ),
}
EDGES = {"407": ["-31496#0", "--31496#0"], "1429": ["-31622#2", "-30668#14"]}
SITE_INFO = ["A", "AD", "AE", "AG", "AH", "AI", "AJ"]
ORIGINAL = {
    "motorway_merge": "-31622#7-AddedOnRampEdge",
    "signal_approach": "--30542#1",
}


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def fetch(year, cache):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"counts{year}.xlsx"
    stamp, checksum = ARCHIVES[year]
    if not path.exists():
        link = f"https://download.data.public.lu/resources/pch-comptage-trafic/{stamp}/donneestrafic-{year}.xlsx"
        tmp = path.with_suffix(".download")
        with urlopen(link, timeout=120) as source, tmp.open("wb") as out:
            shutil.copyfileobj(source, out)
        if hashlib.sha256(tmp.read_bytes()).hexdigest() != checksum:
            raise ValueError(f"Wrong digest for {year}")
        tmp.replace(path)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum, path
    return path


def workbook(path, year):
    records, locations = {}, {}
    weekdays = {
        date(year, 10, day)
        for day in range(1, 24)
        if date(year, 10, day).weekday() in (1, 2, 3)
    }
    # The verified workbooks have one row per station, date, direction and class.
    # Stream the sheet and decode just the two selected stations plus each site's
    # first record. Loading whole Excel XML trees requires multiple GB of memory.
    with ZipFile(path) as book:
        strings = [
            "".join(s.itertext())
            for s in ET.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        with book.open("xl/worksheets/sheet1.xml") as stream:
            partial = b""
            while block := stream.read(1 << 20):
                rows = (partial + block).split(b"</row>")
                partial = rows.pop()
                for raw in rows:
                    match = re.search(rb'<c r="A[0-9]+"[^>]*><v>([0-9]+)</v>', raw)
                    if not match:
                        continue
                    sid = match.group(1).decode()
                    if sid in locations and sid not in EDGES:
                        continue
                    cells = {
                        col.decode(): (
                            strings[int(v)] if b't="s"' in attr else v.decode()
                        )
                        for col, attr, v in re.findall(
                            rb'<c r="([A-Z]+)[0-9]+"([^>]*?)><v>([^<]*)</v></c>', raw
                        )
                    }
                    if cells["A"] == "POSTE_ID":
                        continue
                    site = tuple(cells[k] for k in SITE_INFO)
                    if sid in locations:
                        assert locations[sid] == site, (sid, locations[sid], site)
                    locations[sid] = site
                    if sid not in EDGES or cells["D"] != "U":
                        continue
                    when = date(1899, 12, 30) + timedelta(days=int(cells["B"]))
                    if when in weekdays:
                        key = sid, when, int(cells["C"])
                        assert key not in records
                        records[key] = int(cells["M"]) if "M" in cells else None
    expected = []
    for sid in EDGES:
        for when in sorted(weekdays):
            a, b, both = (records.get((sid, when, d)) for d in (1, 2, 3))
            if None not in (a, b, both):
                assert a + b == both, (sid, when, a, b, both)
            expected.append(
                dict(year=year, station=sid, date=when, dir1=a, dir2=b, two_way=both)
            )
    return locations, expected


def coordinates(point, source, target):
    cmd = ["cs2cs", "-f", "%.6f", *source, "+to", *target]
    answer = subprocess.run(
        cmd,
        input=f"{point[0]} {point[1]}\n",
        text=True,
        capture_output=True,
        check=True,
    )
    return tuple(map(float, answer.stdout.split()[:2]))


def place(network, locations):
    location = network.find("location")
    utm = location.get("projParameter").split()
    offset = tuple(map(float, location.get("netOffset").split(",")))
    luref = ["+init=epsg:2169"]
    summary, lane_rows = [], []
    for label, eid in ORIGINAL.items():
        edge = network.find(f"edge[@id='{eid}']")
        last = tuple(map(float, edge.find("lane").get("shape").split()[-1].split(",")))
        xy = coordinates(tuple(a - b for a, b in zip(last, offset)), utm, luref)
        closest = min(
            (math.dist(xy, tuple(map(float, meta[-2:]))), meta)
            for meta in locations.values()
        )
        distance, meta = closest
        summary.append(
            dict(
                gate=label,
                edge=eid,
                nearest_station=meta[0],
                locality=meta[1],
                road=meta[2],
                distance_m=round(distance, 1),
                stations_in_archive=len(locations),
            )
        )
    detectors = ET.Element("additional")
    for sid, edges in EDGES.items():
        xy = coordinates(locations[sid][-2:], luref, utm)
        x, y = (a + b for a, b in zip(xy, offset))
        for eid in edges:
            edge = network.find(f"edge[@id='{eid}']")
            assert edge is not None
            for lane in edge.findall("lane"):
                points = [
                    tuple(map(float, p.split(","))) for p in lane.get("shape").split()
                ]
                along = 0
                candidates = []
                for a, b in zip(points, points[1:]):
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    length = math.hypot(dx, dy)
                    if not length:
                        continue
                    t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / length**2))
                    distance = math.hypot(x - a[0] - t * dx, y - a[1] - t * dy)
                    candidates.append((distance, along + t * length, dx, dy))
                    along += length
                distance, segment_position, dx, dy = min(candidates)
                position = segment_position / along * float(lane.get("length"))
                direction = (
                    ("east" if dx > 0 else "west")
                    if sid == "407"
                    else ("north" if dy > 0 else "south")
                )
                lid = lane.get("id")
                det_id = f'pch{sid}_{direction}_{lane.get("index")}'
                ET.SubElement(
                    detectors,
                    "inductionLoop",
                    id=det_id,
                    lane=lid,
                    pos=f"{position:.3f}",
                    period="300",
                    file="pch_counts.xml",
                )
                lane_rows.append(
                    dict(
                        station=sid,
                        road=locations[sid][2],
                        direction=direction,
                        loop=det_id,
                        lane=lid,
                        position_m=round(position, 3),
                        length_m=lane.get("length"),
                        residual_m=round(distance, 2),
                        bearing_deg=round(math.degrees(math.atan2(dx, dy)) % 360, 1),
                    )
                )
    ET.indent(detectors)
    return summary, lane_rows, detectors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=ROOT / "data/pch")
    parser.add_argument("--output", type=Path, default=ROOT / "results/validation/pch")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    dates, nearest, summary = [], [], []
    network = ET.parse(ROOT / "data/lust/lust.net.xml").getroot()
    for year in ARCHIVES:
        locations, observations = workbook(fetch(year, args.archives), year)
        audit, lanes, detectors = place(network, locations)
        assert ET.tostring(detectors) == ET.tostring(
            ET.parse(ROOT / "config/pch_detectors.add.xml").getroot()
        )
        nearest.extend(dict(year=year, **r) for r in audit)
        dates.extend(observations)
        for sid in EDGES:
            selected = [r for r in observations if r["station"] == sid]
            values = [r["two_way"] for r in selected if r["two_way"] is not None]
            summary.append(
                dict(
                    year=year,
                    station=sid,
                    eligible=len(selected),
                    available=len(values),
                    zeroes=values.count(0),
                    median=median(values) if values else None,
                    minimum=min(values, default=None),
                    maximum=max(values, default=None),
                )
            )
    write_csv(args.output / "observations.csv", dates)
    write_csv(args.output / "field_summary.csv", summary)
    write_csv(args.output / "original_gates.csv", nearest)
    write_csv(args.output / "placements.csv", lanes)
    for r in summary:
        print(r)


if __name__ == "__main__":
    main()
