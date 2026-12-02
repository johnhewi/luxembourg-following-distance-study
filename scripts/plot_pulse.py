#!/usr/bin/env python3
"""Plot matched brake-pulse responses and their between-seed ranges."""
import csv
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
with (ROOT / "results/pulse/response.csv").open(newline="") as stream:
    runs = list(csv.DictReader(stream))

fig, axes = plt.subplots(1, 2, figsize=(8.4, 2.95), layout="constrained")
for tau, color, symbol in [(1.0, "#0072b2", "o"), (1.5, "#d55e00", "^"), (2.0, "#00845e", "s")]:
    rows = [r for r in runs if float(r["tau"]) == tau]
    if not rows:
        raise ValueError(f"Missing pulse treatment {tau}")
    seeds = {r["seed"] for r in rows}
    ranks = sorted({int(r["rank"]) for r in rows})
    if len(seeds) != 3 or ranks != list(range(17)):
        raise ValueError("Missing pulse seeds or vehicle ranks")
    for ax, value in zip(axes, ("peak_deficit_mps", "peak_lag_s")):
        profile, lows, highs = [], [], []
        for rank in ranks:
            at_rank = [r for r in rows if int(r["rank"]) == rank]
            if len(at_rank) != len(seeds) or {r["seed"] for r in at_rank} != seeds:
                raise ValueError(f"Expected one row per pulse seed for rank {rank}")
            vals = [float(r[value]) for r in at_rank]
            if value == "peak_deficit_mps":
                vals = [v / 4 for v in vals]
            profile.append(mean(vals))
            lows.append(min(vals))
            highs.append(max(vals))
        ax.fill_between(ranks, lows, highs, alpha=.12, color=color, linewidth=0)
        ax.plot(ranks, profile, color=color, marker=symbol, markevery=2, linewidth=1.7,
                markersize=4, label=f"{tau:.1f} s")
for ax, title in zip(axes, ("Peak speed deficit / leader pulse", "Lag of peak response (s)")):
    ax.set_title(title, loc="left", fontsize=11, fontweight="semibold", pad=8)
    ax.set_xticks([0, 4, 8, 12, 16])
    ax.set_xlabel("Vehicles behind the leader")
    ax.grid(axis="y", alpha=.2)
    ax.spines[["top", "right"]].set_visible(False)
axes[0].axhline(1, color="#373737", linestyle="--", linewidth=.9, zorder=0)
axes[0].set_ylim(bottom=0)
axes[0].legend(frameon=False, fontsize=8, loc="best", title="Target mean gap", title_fontsize=8)
fig.savefig(ROOT / "paper/pulse.png", dpi=200, facecolor="white")
