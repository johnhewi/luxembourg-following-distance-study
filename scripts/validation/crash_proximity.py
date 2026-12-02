#!/usr/bin/env python3
"""Count geocoded AET cases within 10, 20 or 50 m of the archived LuST lanes."""
import argparse
import csv
from math import hypot, inf
from pathlib import Path
import xml.etree.ElementTree as ET

from crashes import AET_RETAINED, ROOT, fetch, parse_report
from pch import coordinates

DISTANCES = (10, 20, 50)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT / "data/safety")
    parser.add_argument("--network", type=Path, default=ROOT / "data/lust/lust.net.xml")
    parser.add_argument(
        "--output", type=Path, default=ROOT / "results/safety/proximity.csv"
    )
    args = parser.parse_args()
    fetch(args.cache)
    net = ET.parse(args.network).getroot()
    location = net.find("location")
    proj = location.get("projParameter").split()
    dx, dy = map(float, location.get("netOffset").split(","))

    # Include junction connectors. Each modeled lane is represented by its own polyline.
    segments = []
    xmin = ymin = inf
    xmax = ymax = -inf
    for lane in net.findall("edge/lane"):
        shape = [tuple(map(float, xy.split(","))) for xy in lane.get("shape").split()]
        for x, y in shape:
            xmin, ymin, xmax, ymax = (
                min(xmin, x),
                min(ymin, y),
                max(xmax, x),
                max(ymax, y),
            )
        for (x, y), (xx, yy) in zip(shape, shape[1:]):
            vx, vy = xx - x, yy - y
            norm = vx * vx + vy * vy
            if norm:
                segments.append((x, y, vx, vy, norm))
    limit = max(DISTANCES)
    rows = []
    for year, expected in AET_RETAINED.items():
        (pdf,) = args.cache.glob(f"rapport-de-synthese-route-{year}-*.pdf")
        events = parse_report(pdf, year)
        assert len(events) == expected
        nearby = []
        for _, day, hour, lon, lat, _ in events:
            x, y = coordinates((lon, lat), ["+proj=longlat", "+datum=WGS84"], proj)
            x, y = x + dx, y + dy
            if not (
                xmin - limit <= x <= xmax + limit and ymin - limit <= y <= ymax + limit
            ):
                continue
            best = inf
            for ax, ay, vx, vy, norm in segments:
                rx, ry = x - ax, y - ay
                t = max(0.0, min(1.0, (rx * vx + ry * vy) / norm))
                best = min(best, hypot(rx - t * vx, ry - t * vy))
            nearby.append((best, day.weekday() < 5 and hour == 8))
        for radius in DISTANCES:
            rows.append(
                dict(
                    year=year,
                    radius_m=radius,
                    national_retained=len(events),
                    within_distance=sum(d <= radius for d, _ in nearby),
                    weekday_08_09=sum(d <= radius and peak for d, peak in nearby),
                )
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for r in DISTANCES:
        subset = [row for row in rows if row["radius_m"] == r]
        print(
            r,
            sum(row["within_distance"] for row in subset),
            sum(row["weekday_08_09"] for row in subset),
        )


if __name__ == "__main__":
    main()
