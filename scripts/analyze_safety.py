#!/usr/bin/env python3
"""Compute simulator collision rates and longitudinal TTC episode rates for city runs."""
import argparse
from collections import defaultdict
import csv
import gzip
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEP = 0.1
THRESHOLDS = (1.0, 1.5)


class Episodes:
    def __init__(self, threshold):
        self.threshold = threshold
        self.count = 0
        self.below_samples = 0
        self.reset()

    def reset(self):
        self.active = False
        self.below = 0
        self.above = 0

    def observe(self, ttc):
        if ttc <= self.threshold:
            self.below_samples += 1
            self.below += 1
            self.above = 0
            if self.below >= 3 and not self.active:
                self.count += 1
                self.active = True
        else:
            self.below = 0
            self.above += 1
            if self.above >= 10:
                self.active = False


class Probe:
    def __init__(self):
        self.previous = None
        self.exposure = 0
        self.observed = 0
        self.episodes = [Episodes(t) for t in THRESHOLDS]

    def observe(self, t, leader, lane, gap, speed, lead_speed):
        self.observed += 1
        eligible = bool(
            leader
            and lane
            and not lane.startswith(":")
            and 0 <= gap <= 150
            and lead_speed >= 0
            and speed >= 2
        )
        key = (leader, lane)
        adjacent = self.previous == (t - 1, key)
        if not eligible or not adjacent:
            for detector in self.episodes:
                detector.reset()
        if eligible and adjacent:
            self.exposure += 1
            closing = speed - lead_speed
            ttc = gap / closing if closing > 0 else math.inf
            for detector in self.episodes:
                detector.observe(ttc)
        self.previous = (t, key) if eligible else None


def load_panel(directory, meta):
    probes = {i: Probe() for i in meta["probe_ids"]}
    with gzip.open(directory / "probes.csv.gz", "rt", newline="") as stream:
        for r in csv.DictReader(stream):
            tick = round(float(r["time"]) / STEP)
            if not 288000 <= tick < 324000:
                raise ValueError(f"Out-of-window TTC record in {directory}")
            probes[r["id"]].observe(
                tick,
                r["leaderID"],
                r["lane"],
                float(r["leaderGap"]),
                float(r["speed"]),
                float(r["leaderSpeed"]),
            )
    if sum(p.observed for p in probes.values()) != meta["probe_rows"]:
        raise ValueError(f"Panel size differs from metadata in {directory}")
    return probes


def add_rates(row):
    row["collisions_per_million_vehicle_km"] = (
        1e6 * row["collisions"] / row["vehicle_km"]
    )
    if "eligible_following_hours" in row:
        h = row["eligible_following_hours"]
        for level in THRESHOLDS:
            count = row[f"episodes_{level:.1f}s"]
            row[f"episodes_{level:.1f}s_per_1000h"] = 1000 * count / h if h else ""


def report(study, runs):
    records = []
    for directory in sorted(runs.glob("load*_tau*_seed*")):
        if not (directory / "metadata.json").exists():
            continue
        info = json.loads((directory / "metadata.json").read_text())
        if info["end"] != 32400:
            raise ValueError(f"Incomplete run {directory}")
        with (directory / "bins.csv").open() as f:
            bins = [r for r in csv.DictReader(f) if int(r["begin"]) >= 28800]
        if [int(r["begin"]) for r in bins] != list(range(28800, 32400, 300)):
            raise ValueError(f"Missing measurement bin {directory}")
        key = dict(study=study, load=info["load"], tau=info["tau"], seed=info["seed"])
        record = key | dict(
            collisions=sum(int(r["collisions"]) for r in bins),
            vehicle_km=sum(float(r["vehicle_km"]) for r in bins),
        )
        if study == "idm":
            if info["step"] != STEP:
                raise ValueError("Expected 10 Hz probe panel")
            probes = load_panel(directory, info)
            record["observed_probe_runs"] = sum(p.observed > 0 for p in probes.values())
            record["eligible_following_hours"] = (
                sum(p.exposure for p in probes.values()) * STEP / 3600
            )
            for i, level in enumerate(THRESHOLDS):
                record[f"episodes_{level:.1f}s"] = sum(
                    p.episodes[i].count for p in probes.values()
                )
                record[f"below_{level:.1f}s_vehicle_seconds"] = (
                    sum(p.episodes[i].below_samples for p in probes.values()) * STEP
                )
        records.append(record)
    cells = []
    groups = defaultdict(list)
    for record in records:
        groups[record["load"], record["tau"]].append(record)
    for (load, tau), rows in sorted(groups.items()):
        cell = dict(study=study, load=load, tau=tau, runs=len(rows))
        for k in rows[0]:
            if k not in ("study", "load", "tau", "seed"):
                cell[k] = sum(r[k] for r in rows)
        cells.append(cell)
    for row in cells + records:
        add_rates(row)
    return records, cells


def verify_detector():
    # TTC = 1.25 s (5 m / 4 m/s). Require 3 low frames, suppress 9-frame
    # chatter, rearm after 10 safe frames, and split at a leader change.
    p = Probe()
    t = 0

    def record(n, gap=5, lead="lead", lane="edge_0", speed=8, lead_speed=4):
        nonlocal t
        for _ in range(n):
            p.observe(t, lead, lane, gap, speed, lead_speed)
            t += 1

    record(3)
    assert p.exposure == 2 and p.episodes[1].count == 0
    record(1)
    record(9, gap=8)
    record(5)
    assert p.episodes[1].count == 1 and p.episodes[0].count == 0
    record(10, lead_speed=9)
    record(3, gap=4)
    assert [d.count for d in p.episodes] == [1, 2]
    old = p.exposure
    record(4, lane=":junction_0")
    record(1, lead="new")
    record(2, lead="new")
    assert p.exposure == old + 2 and p.episodes[1].count == 2
    record(1, lead="new")
    assert p.episodes[1].count == 3
    old = p.exposure
    record(4, gap=-1, lead="")
    record(4, lead_speed=-1)
    record(2, speed=0)
    assert p.exposure == old
    t += 10
    record(1)
    assert p.exposure == old


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=["krauss", "idm"], default="idm")
    parser.add_argument("--runs", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    verify_detector()
    if args.self_test:
        return
    base = ROOT / ("results/highres" if args.study == "idm" else "results")
    runs, cells = report(args.study, args.runs or base / "runs")
    if not runs:
        parser.error("No completed city runs")
    dest = args.output or base / "safety"
    dest.mkdir(parents=True, exist_ok=True)
    for name, rows in [("runs.csv", runs), ("cells.csv", cells)]:
        with (dest / name).open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
