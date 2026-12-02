#!/usr/bin/env python3
"""Summarize realized network production and accumulation in each peak five-minute bin."""
import argparse
import csv
import io
import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
SEED = 11
TAUS = (1.0, 1.5, 2.0)
PEAK, END, PERIOD = 28800, 32400, 300


def measure(inputs, design):
    observations, maxima = [], []
    for tau in TAUS:
        peak_bins, whole_hours = [], []
        for load in sorted(design):
            if SEED not in design[load]:
                raise ValueError(f"Seed {SEED} missing from design at load {load}")
            case = inputs / f"load{load:g}_tau{tau:g}_seed{SEED}"
            metadata = json.loads((case / "metadata.json").read_text())
            if (
                metadata["load"],
                metadata["tau"],
                metadata["seed"],
                metadata["peak"],
                metadata["end"],
            ) != (load, tau, SEED, PEAK, END):
                raise ValueError(f"Unexpected configuration in {case}")
            with (case / "bins.csv").open() as f:
                rows = [r for r in csv.DictReader(f) if int(r["begin"]) >= PEAK]
            if [int(r["begin"]) for r in rows] != list(range(PEAK, END, PERIOD)) or any(
                int(r["end"]) - int(r["begin"]) != PERIOD for r in rows
            ):
                raise ValueError(f"Unexpected sampling intervals in {case}")
            spine = dict(tau=tau, load=load, seed=SEED)
            points = [
                spine
                | dict(
                    begin=int(r["begin"]),
                    duration_s=PERIOD,
                    mean_running=float(r["mean_running"]),
                    production_veh_km_h=3600 / PERIOD * float(r["vehicle_km"]),
                    completions_h=3600 / PERIOD * int(r["arrived"]),
                )
                for r in rows
            ]
            peak_bins.extend(points)
            whole_hours.append(
                spine
                | dict(
                    begin=PEAK,
                    duration_s=END - PEAK,
                    mean_running=mean(r["mean_running"] for r in points),
                    production_veh_km_h=sum(float(r["vehicle_km"]) for r in rows),
                    completions_h=sum(int(r["arrived"]) for r in rows),
                )
            )
        observations.extend(peak_bins)
        for candidates in (peak_bins, whole_hours):
            top = max(r["production_veh_km_h"] for r in candidates)
            maxima.extend(r for r in candidates if r["production_veh_km_h"] == top)
    return observations, maxima


def encode(rows):
    text = io.StringIO(newline="")
    writer = csv.DictWriter(text, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(
        {k: format(v, ".12g") if isinstance(v, float) else v for k, v in row.items()}
        for row in rows
    )
    return text.getvalue()


def plot(observations, maxima, target):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    loads = sorted({row["load"] for row in observations})
    fig, axes = plt.subplots(1, 3, figsize=(8.8, 3.1), sharex=True, sharey=True)
    colors = ["#4477aa", "#228833", "#ee7733", "#663377"]
    markers = ["o", "s", "^", "D"]
    for ax, tau in zip(axes, TAUS):
        for load, color, marker in zip(loads, colors, markers, strict=True):
            pts = [r for r in observations if r["tau"] == tau and r["load"] == load]
            x = [r["mean_running"] / 1000 for r in pts]
            y = [r["production_veh_km_h"] / 1000 for r in pts]
            ax.plot(x, y, color=color, alpha=0.58, linewidth=0.9)
            ax.scatter(x, y, color=color, s=14, marker=marker, zorder=3)
        for r in maxima:
            if r["tau"] == tau and r["duration_s"] == PERIOD:
                ax.scatter(
                    r["mean_running"] / 1000,
                    r["production_veh_km_h"] / 1000,
                    s=60,
                    facecolor="none",
                    edgecolor="#202020",
                    linewidth=1.1,
                    zorder=5,
                )
        ax.set_title(
            f"{tau:.1f} s target", loc="left", fontsize=11, fontweight="semibold"
        )
        ax.grid(alpha=0.22)
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].set_ylabel("Production\n(thousand vehicle-km/h)")
    fig.supxlabel("Mean vehicles in the network (thousands)", fontsize=10, y=0.13)
    handles = [
        Line2D(
            [], [], color=c, marker=m, markersize=4, linewidth=1, label=f"{v:g}× demand"
        )
        for v, c, m in zip(loads, colors, markers, strict=True)
    ]
    handles.append(
        Line2D(
            [],
            [],
            color="black",
            marker="o",
            markersize=7,
            markerfacecolor="none",
            linestyle="none",
            label="Highest 5-min rate",
        )
    )
    fig.legend(handles=handles, loc="lower center", ncols=5, frameon=False, fontsize=8)
    fig.subplots_adjust(left=0.097, right=0.992, bottom=0.32, top=0.88, wspace=0.11)
    fig.savefig(target, dpi=220, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "results/highres/runs")
    parser.add_argument("--output", type=Path, default=ROOT / "results/highres/mfd")
    parser.add_argument("--figure", type=Path, default=ROOT / "paper/mfd.png")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify published CSVs without rendering the chart.",
    )
    parser.add_argument("--no-figure", action="store_true")
    args = parser.parse_args()
    design = {
        float(k): v
        for k, v in json.loads((ROOT / "config/city_design.json").read_text())[
            "idm"
        ].items()
    }
    obs, maxima = measure(args.runs, design)
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in [
        ("five_minutes.csv", obs),
        ("highest_sampled_production.csv", maxima),
    ]:
        path = args.output / name
        if args.check:
            if path.read_text() != encode(rows):
                raise ValueError(f"Derived data differ in {path}")
        else:
            path.write_text(encode(rows))
    if not (args.check or args.no_figure):
        args.figure.parent.mkdir(parents=True, exist_ok=True)
        plot(obs, maxima, args.figure)


if __name__ == "__main__":
    main()
