#!/usr/bin/env python3
"""Illustrate the 10 Hz oscillation mechanism and rank-specific amplitude gain."""
import csv
import gzip
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/waves/idm_wave_10hz"
with gzip.open(DATA / "tau1_seed11.csv.gz", "rt", newline="") as stream:
    history = [r for r in csv.DictReader(stream) if 330 <= float(r["time"]) <= 450]
with (DATA / "response.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
assert len(rows) == 153
plt.rcParams.update(
    {
        "font.size": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.labelcolor": "#253643",
        "xtick.color": "#253643",
        "ytick.color": "#253643",
    }
)
fig, axes = plt.subplots(1, 2, figsize=(6.65, 2.85), layout="constrained")
ax = axes[0]
for rank, label, color, style in [
    (0, "Leader", "#405060", "--"),
    (16, "Follower 16", "#0072b2", "-"),
]:
    ax.plot(
        [float(r["time"]) - 330 for r in history],
        [float(r[f"perturbed{rank}"]) for r in history],
        style,
        label=label,
        color=color,
        lw=1.45,
    )
ax.set(
    xlabel="Time in last two cycles (s)",
    ylabel="Speed (m/s)",
    xticks=[0, 30, 60, 90, 120],
)
ax.set_title("How the speed wave travels", loc="left", weight="bold", fontsize=9.5)
ax.legend(
    frameon=False, loc="upper center", ncols=2, fontsize=7, bbox_to_anchor=(0.5, -0.23)
)
ax = axes[1]
ax.axhline(1, color="#677781", lw=0.85, ls="--")
for tau, color, marker in [
    (1.0, "#0072b2", "o"),
    (1.5, "#d55e00", "^"),
    (2.0, "#00845e", "s"),
]:
    by_rank = [
        [
            float(r["fundamental_gain"])
            for r in rows
            if int(r["rank"]) == k and float(r["tau"]) == tau
        ]
        for k in range(17)
    ]
    assert all(len(values) == 3 for values in by_rank)
    ax.plot(
        range(17),
        list(map(mean, by_rank)),
        color=color,
        marker=marker,
        markevery=4,
        ms=3.4,
        label=f"{tau:.1f} s",
        lw=1.4,
    )
    ax.fill_between(
        range(17),
        list(map(min, by_rank)),
        list(map(max, by_rank)),
        color=color,
        alpha=0.15,
    )
ax.set(
    xlabel="Follower rank (0 = leader)",
    ylabel="Amplitude / leader amplitude",
    xticks=[0, 4, 8, 12, 16],
    ylim=(0.97, 1.46),
)
ax.set_title(
    "Amplification by time-gap center", loc="left", weight="bold", fontsize=9.5
)
ax.legend(
    frameon=False, loc="upper center", ncols=3, fontsize=7, bbox_to_anchor=(0.5, -0.23)
)
for ax in axes:
    ax.grid(axis="y", alpha=0.22)
fig.savefig(ROOT / "paper/wave.png", dpi=300)
