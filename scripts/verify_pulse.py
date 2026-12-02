#!/usr/bin/env python3
"""Recompute all reported speed, deceleration and timing responses from paired traces."""
import csv
import gzip
import itertools
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(directory):
    traces = defaultdict(list)
    with gzip.open(directory / "traces.csv.gz", "rt", newline="") as stream:
        for row in csv.DictReader(stream):
            key = float(row["tau"]), int(row["seed"]), int(row["rank"])
            traces[key].append(
                (
                    float(row["time"]),
                    float(row["control_mps"]) - float(row["pulse_mps"]),
                )
            )
    expected = set(itertools.product([1, 1.5, 2], [11, 22, 33], range(17)))
    assert set(traces) == expected
    with (directory / "response.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            key = float(row["tau"]), int(row["seed"]), int(row["rank"])
            expected.remove(key)
            history = traces[key]
            assert [t for t, _ in history] == [i / 2 for i in range(1, 421)]
            assert all(d == 0 for t, d in history if t <= 90)
            event = [(t, d) for t, d in history if t >= 90]
            peak, value = max(event, key=lambda td: td[1])
            accel = max(2 * (b - a) for (_, a), (_, b) in zip(event, event[1:]))
            onset = next((t for t, d in event if d >= 0.5), None)
            measures = dict(
                peak_deficit_mps=value,
                gain=value / 4,
                extra_decel_mps2=accel,
                peak_lag_s=peak - 94,
                final_deficit_mps=event[-1][1],
            )
            if onset is None:
                assert row["onset_lag_s"] == ""
            else:
                measures["onset_lag_s"] = onset - 90.5
            for name, v in measures.items():
                assert abs(float(row[name]) - v) <= 0.00000051, (
                    key,
                    name,
                    v,
                    row[name],
                )
    assert not expected
    with (directory / "diagnostics.csv").open(newline="") as stream:
        diagnostics = list(csv.DictReader(stream))
    assert {(float(r["tau"]), int(r["seed"]), r["arm"]) for r in diagnostics} == set(
        itertools.product([1, 1.5, 2], [11, 22, 33], ["pulse", "control"])
    )
    for r in diagnostics:
        assert [
            int(r[name])
            for name in (
                "tracked_vehicles",
                "samples",
                "collisions",
                "teleports",
                "arrivals",
            )
        ] == [17, 420, 0, 0, 0]
    print(
        f"Verified {directory.name}: 18 arms, 153 rank responses, 64,260 paired speed observations."
    )


if __name__ == "__main__":
    for group in ["pulse", "pulse_idm"]:
        verify(ROOT / "results" / group)
