#!/usr/bin/env python3
"""Recompute the high-rate responses and convergence table from archived trajectories."""
import csv
import gzip
import itertools
from pathlib import Path
from statistics import mean

from run_waves import RANKS, SEEDS, TAUS, summarize

ROOT = Path(__file__).resolve().parents[1]


def verify(directory, stimulus, hz):
    with (directory / "response.csv").open(newline="") as stream:
        values = list(csv.DictReader(stream))
    by_key = {(float(r["tau"]), int(r["seed"]), int(r["rank"])): r for r in values}
    keys = set(itertools.product(TAUS, SEEDS, RANKS))
    assert len(values) == len(keys) and set(by_key) == keys
    with (directory / "diagnostics.csv").open(newline="") as stream:
        checks = list(csv.DictReader(stream))
    end = 210 if stimulus == "pulse" else 540
    assert len(checks) == 18
    assert {(float(r["tau"]), int(r["seed"]), r["arm"]) for r in checks} == set(
        itertools.product(TAUS, SEEDS, ["control", "perturbed"])
    )
    assert all(
        [
            int(r[k])
            for k in ("samples", "tracked", "collisions", "teleports", "arrivals")
        ]
        == [end * hz, 17, 0, 0, 0]
        for r in checks
    )
    for tau, seed in itertools.product(TAUS, SEEDS):
        ctrl, response = [], []
        with gzip.open(
            directory / f"tau{tau:g}_seed{seed}.csv.gz", "rt", newline=""
        ) as stream:
            for i, r in enumerate(csv.DictReader(stream), start=1):
                assert abs(float(r["time"]) - i / hz) < 1e-7
                ctrl.append([float(r[f"control{k}"]) for k in RANKS])
                response.append([float(r[f"perturbed{k}"]) for k in RANKS])
        assert len(ctrl) == end * hz
        for r in summarize(ctrl, response, 1 / hz, stimulus, tau, seed):
            expected = by_key[tau, seed, r["rank"]]
            for key, value in r.items():
                if value == "":
                    assert expected[key] == ""
                else:
                    assert abs(float(expected[key]) - float(value)) < 0.0000005, (
                        directory,
                        key,
                        value,
                    )
    return by_key


if __name__ == "__main__":
    for stimulus, hz in itertools.product(["pulse", "wave"], [10, 20]):
        source = ROOT / f"results/waves/idm_{stimulus}_{hz}hz"
        data = verify(source, stimulus, hz)
        field = "peak_gain" if stimulus == "pulse" else "fundamental_gain"
        tail = [
            mean(float(data[tau, seed, 16][field]) for seed in SEEDS) for tau in TAUS
        ]
        print(source.name, "verified. Mean tail gains", *[f"{v:.4f}" for v in tail])
