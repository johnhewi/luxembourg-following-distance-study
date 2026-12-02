#!/usr/bin/env python3
"""Compute observed crash counts and exposure-based frequency estimates from Luxembourg agencies."""
import argparse
import calendar
import csv
from datetime import date, timedelta
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "inputs/safety"
AET_RETAINED = {2018: 28, 2019: 21, 2020: 21, 2021: 21, 2022: 35, 2023: 24, 2024: 18}
MONTHS = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split()
DAYS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
CITY_NAME = "Luxembourg"


def fetch(cache):
    cache.mkdir(parents=True, exist_ok=True)
    with (SOURCES / "sources.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            p = cache / row["filename"]
            if p.name == "statec.csv":
                # The national statistics API is live and may revise historic records.
                p.write_bytes(gzip.decompress((SOURCES / "statec.csv.gz").read_bytes()))
            elif not p.exists():
                tmp = p.with_suffix(".download")
                with urlopen(row["url"], timeout=120) as response, tmp.open(
                    "wb"
                ) as stream:
                    shutil.copyfileobj(response, stream)
                assert hashlib.sha256(tmp.read_bytes()).hexdigest() == row["sha256"], p
                tmp.replace(p)
            assert hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"], p


def in_ring(x, y, ring):
    inside = False
    for a, b in zip(ring, ring[1:]):
        if (a[1] > y) != (b[1] > y):
            crossover = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])
            if x < crossover:
                inside = not inside
    return inside


def in_polygon(x, y, shape):
    polygons = (
        shape["coordinates"]
        if shape["type"] == "MultiPolygon"
        else [shape["coordinates"]]
    )
    assert shape["type"] in ("MultiPolygon", "Polygon")
    return any(
        in_ring(x, y, p[0]) and not any(in_ring(x, y, h) for h in p[1:])
        for p in polygons
    )


def boundary_distance(x, y, shape):
    """Approximate short distances around Luxembourg City with local metres per degree."""
    xscale = 111_320 * math.cos(math.radians(49.60))
    yscale = 111_132
    polygons = (
        shape["coordinates"]
        if shape["type"] == "MultiPolygon"
        else [shape["coordinates"]]
    )
    best = math.inf
    for polygon in polygons:
        for ring in polygon:
            for a, b in zip(ring, ring[1:]):
                dx, dy = xscale * (b[0] - a[0]), yscale * (b[1] - a[1])
                px, py = xscale * (x - a[0]), yscale * (y - a[1])
                norm = dx * dx + dy * dy
                t = max(0, min(1, (px * dx + py * dy) / norm)) if norm else 0
                best = min(best, math.hypot(px - t * dx, py - t * dy))
    return best


def parse_report(pdf, year):
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf), "-"], text=True)
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    sections = re.split(r"identifiant\s*:\s*", text)[1:]
    assert len(sections) == AET_RETAINED[year], (year, len(sections))
    events = []
    for section in sections:
        pos = re.match(
            r"(20\d\d-[a-z]+-\d+).*?(\d+[.,]\d+)\s*°?\s*e\s*[-–—]?\s*(\d+[.,]\d+)\s*°?\s*n",
            section[:230],
            re.S,
        )
        assert pos is not None, section[:230]
        row = re.search(
            r"(\d{1,2})(?:er)?(?:[ /\.]+)([a-z]+|\d{1,2})(?:[ /\.]+)(20\d\d)\s+("
            + "|".join(DAYS)
            + r")\s+(\d{1,2})\s*[:h]\s*(\d{2})",
            section[:2200],
        )
        assert row is not None, (pos[1], section[:1250])
        day, mon, yr, dow, hour, minute = row.groups()
        mon = int(mon) if mon.isdigit() else MONTHS.index(mon) + 1
        when = date(int(yr), mon, int(day))
        assert when.year == year and 0 <= int(hour) < 24 and 0 <= int(minute) < 60
        events.append(
            (
                pos[1],
                when,
                int(hour),
                float(pos[2].replace(",", ".")),
                float(pos[3].replace(",", ".")),
                dow,
            )
        )
    assert len(set(e[0] for e in events)) == len(events)
    return events


def poisson_interval(events, exposure):
    # Garwood equal-tail 95% confidence limits for a constant Poisson rate.
    def solve(k, target):
        def cdf(mu):
            return sum(
                math.exp(-mu + j * math.log(mu) - math.lgamma(j + 1))
                for j in range(k + 1)
            )

        low, high = 0.0, 2.0 * max(k + 1, 5) + 20
        for _ in range(65):
            mid = (low + high) / 2
            if cdf(mid) > target:
                low = mid
            else:
                high = mid
        return (low + high) / 2

    lower = solve(events - 1, 0.975) if events else 0
    return lower / exposure, solve(events, 0.025) / exposure


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=ROOT / "data/safety")
    p.add_argument("--output", type=Path, default=ROOT / "results/safety")
    args = p.parse_args()
    cache = args.cache
    fetch(cache)
    boundary = json.loads((cache / "communes4326.geojson").read_bytes())
    features = [
        x for x in boundary["features"] if x["properties"]["COMMUNE"] == CITY_NAME
    ]
    assert len(features) == 1
    shape = features[0]["geometry"]
    with (cache / "statec.csv").open(newline="") as f:
        state = list(csv.DictReader(f))
    population = "GEO: Geographic level"
    severity = "SEVERITY_ACC: Accident severity"
    annual = []
    boundary_cases = []
    for year in range(2015, 2025):
        cells = {
            (r[population].split(":")[0], r[severity].split(":")[0]): int(
                r["OBS_VALUE"]
            )
            for r in state
            if int(r["TIME_PERIOD: Time period"]) == year
        }
        city_canton = "LU00003"
        assert (
            cells[city_canton, "_T"]
            == cells[city_canton, "NM"] + cells[city_canton, "M"]
        )
        record = dict(
            year=year,
            canton_injury_crashes=cells[city_canton, "_T"],
            canton_fatal_crashes=cells[city_canton, "M"],
            statec_national_fatal=cells["_T", "M"],
            aet_national_retained=None,
            aet_commune_fatal=None,
            aet_commune_weekday_08_09=None,
            weekday_hours=None,
        )
        if year in AET_RETAINED:
            (pdf,) = cache.glob(f"rapport-de-synthese-route-{year}-*.pdf")
            events = parse_report(pdf, year)
            mapped = [e for e in events if in_polygon(e[3], e[4], shape)]
            for event in events:
                ident, day, hour, lon, lat, _ = event
                distance = boundary_distance(lon, lat, shape)
                if distance <= 50:
                    boundary_cases.append(
                        dict(
                            year=year,
                            report_id=ident,
                            included=event in mapped,
                            boundary_distance_m=round(distance, 1),
                            weekday_peak=day.weekday() < 5 and hour == 8,
                        )
                    )
            record.update(
                aet_national_retained=len(events),
                aet_commune_fatal=len(mapped),
                aet_commune_weekday_08_09=sum(
                    d.weekday() < 5 and hour == 8 for _, d, hour, *_ in mapped
                ),
                weekday_hours=sum(
                    (date(year, 1, 1) + timedelta(days=i)).weekday() < 5
                    for i in range(365 + calendar.isleap(year))
                ),
            )
            for ident, day, _, _, _, dow in events:
                if DAYS[day.weekday()] != dow:
                    print("Weekday label differs from calendar:", ident, day, dow)
        annual.append(record)
    rates = []
    for label, col, exp, unit in [
        ("Canton injury crashes", "canton_injury_crashes", None, "calendar year"),
        (
            "AET-retained fatal crashes in commune",
            "aet_commune_fatal",
            None,
            "calendar year",
        ),
        (
            "AET-retained fatal crashes in commune, Mon–Fri 08–09",
            "aet_commune_weekday_08_09",
            "weekday_hours",
            "weekday 08–09 hour",
        ),
    ]:
        values = [r for r in annual if r[col] is not None]
        n = sum(r[col] for r in values)
        exposure = sum(r[exp] for r in values) if exp else len(values)
        lo, hi = poisson_interval(n, exposure)
        rates.append(
            dict(
                endpoint=label,
                period=f'{values[0]["year"]}–{values[-1]["year"]}',
                events=n,
                exposure=exposure,
                unit=unit,
                observed_rate=n / exposure,
                lo95=lo,
                hi95=hi,
            )
        )
    fit = [r["canton_injury_crashes"] for r in annual if r["year"] <= 2022]
    estimate = sum(fit) / len(fit)
    checks = [
        dict(
            train="2015–2022",
            year=r["year"],
            annual_prediction=estimate,
            observed=r["canton_injury_crashes"],
            absolute_error=abs(estimate - r["canton_injury_crashes"]),
        )
        for r in annual
        if r["year"] > 2022
    ]
    args.output.mkdir(parents=True, exist_ok=True)
    for name, records in [
        ("annual.csv", annual),
        ("boundary_cases.csv", boundary_cases),
        ("rates.csv", rates),
        ("holdout.csv", checks),
    ]:
        with (args.output / name).open("w", newline="") as stream:
            w = csv.DictWriter(stream, fieldnames=records[0])
            w.writeheader()
            w.writerows(records)
    for row in rates:
        print(row)


if __name__ == "__main__":
    main()
