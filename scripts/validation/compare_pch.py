#!/usr/bin/env python3
"""Check two modeled 08:00–09:00 cross-section flows against archived field volume."""
import argparse
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--counts", type=Path, default=ROOT / "results/highres/corridor"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "results/validation/pch/comparison.csv"
    )
    args = parser.parse_args()
    field = ROOT / "results/validation/pch"
    sites = read(field / "field_summary.csv")
    lanes = read(field / "placements.csv")
    rows = []
    for tau in [1, 2]:
        arm = read(args.counts / f"tau{tau}-counts.csv")
        peak = [v for v in arm if 28800 <= float(v["begin"]) < 32400]
        for site in sites:
            sid = site["station"]
            loops = {lane["loop"] for lane in lanes if lane["station"] == sid}
            expected = {(t, loop) for t in range(28800, 32400, 300) for loop in loops}
            samples = [v for v in peak if v["id"] in loops]
            assert len(loops) == 6 and len(samples) == len(expected)
            for v in samples:
                t = int(float(v["begin"]))
                assert float(v["end"]) == t + 300
                expected.remove((t, v["id"]))
            assert not expected
            count = sum(int(v["nVehContrib"]) for v in samples)
            entered = sum(int(v["nVehEntered"]) for v in samples)
            typical = float(site["median"]) if site["median"] else None
            delta = None if typical is None else count - typical
            rows.append(
                dict(
                    tau=tau,
                    seed=11,
                    station=sid,
                    year=site["year"],
                    field_days=site["available"],
                    field_median=site["median"],
                    field_min=site["minimum"],
                    field_max=site["maximum"],
                    modeled_two_way=count,
                    modeled_entered=entered,
                    signed_difference=delta,
                    percent_difference=(
                        round(100 * delta / typical, 3) if typical else None
                    ),
                )
            )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
