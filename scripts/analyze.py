#!/usr/bin/env python3
"""Aggregate the LuST experiment's five-minute observations into paired hourly outcomes."""
import argparse
import csv
from collections import defaultdict
import io
import itertools
import json
import math
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
START, PEAK, END, BIN = 25200, 28800, 32400, 300
TAUS = (1.0, 1.5, 2.0)
GATES = ("motorway_merge", "signal_approach")
MEASURES = (
    "arrived", "vehicle_km", "scheduled", "inserted", "running_start", "running_end",
    "waiting_start", "waiting_end", "mean_waiting", "mean_halting", "mean_running",
    "motorway_merge_left", "signal_approach_left", "collisions", "teleports",
)


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def slice_hour(directory):
    bins = read_csv(directory / "bins.csv")
    cols = ("begin", "end", "arrived", "inserted", "scheduled", "ended", "running_start",
            "running_end", "waiting_start", "waiting_end", "mean_waiting", "mean_halting",
            "mean_running", "vehicle_km", "collisions", "teleports")
    bins = [{key: float(row[key]) for key in cols} for row in bins]
    require([r["begin"] for r in bins] == list(range(START, END, BIN)),
            f"{directory}: incomplete two-hour simulation")
    for i, r in enumerate(bins):
        require(all(math.isfinite(x) and x >= 0 for x in r.values()),
                f"{directory}: invalid value in bin {i}")
        require(r["end"] - r["begin"] == BIN, f"{directory}: wrong bin duration")
        require(r["arrived"] == r["ended"], f"{directory}: nonarrival removals")
        require(r["running_end"] - r["running_start"] == r["inserted"] - r["ended"],
                f"{directory}: in-network vehicle balance fails in bin {i}")
        require(r["scheduled"] == r["inserted"] + r["waiting_end"] - r["waiting_start"],
                f"{directory}: origin queue balance fails in bin {i}")
        if i:
            require(r["running_start"] == bins[i - 1]["running_end"] and
                    r["waiting_start"] == bins[i - 1]["waiting_end"],
                    f"{directory}: discontinuous bin boundaries")
    gates = read_csv(directory / "gates.csv")
    gates_config = json.loads((ROOT / "config/gates.json").read_text())
    counts = {}
    for gate in GATES:
        selected = [r for r in gates if r["gate"] == gate]
        require(sorted(float(r["begin"]) for r in selected) == list(range(START, END, BIN)),
                f"{directory}: missing or duplicate observations for {gate}")
        require(all(r["edge"] == gates_config[gate] and
                    float(r["end"]) - float(r["begin"]) == BIN for r in selected),
                f"{directory}: gate edge or duration mismatch")
        counts[gate + "_left"] = sum(int(r["left"]) for r in selected if float(r["begin"]) >= PEAK)
    peak = [r for r in bins if r["begin"] >= PEAK]
    summary = {}
    for key in ("arrived", "inserted", "scheduled", "vehicle_km", "collisions", "teleports"):
        summary[key] = sum(r[key] for r in peak)
    for key in ("mean_running", "mean_waiting", "mean_halting"):
        summary[key] = mean(r[key] for r in peak)
    for key in ("running", "waiting"):
        summary[key + "_start"] = peak[0][key + "_start"]
        summary[key + "_end"] = peak[-1][key + "_end"]
    return summary | counts, bins


def encode_csv(rows):
    result = io.StringIO(newline="")
    writer = csv.DictWriter(result, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: (format(v, ".12g") if isinstance(v, float) else v)
                         for k, v in row.items()})
    return result.getvalue()


def completed_design(study):
    planned = json.loads((ROOT / "config/city_design.json").read_text())[study]
    planned_cases = {(float(load), tau, seed) for load, seeds in planned.items()
                     for tau in TAUS for seed in seeds}
    archived = [(float(r["load"]), float(r["tau"]), int(r["seed"]))
                for r in read_csv(ROOT / "config/city_completed.csv") if r["study"] == study]
    cases = set(archived)
    require(cases and len(cases) == len(archived), "empty or duplicate completed run manifest")
    require(cases <= planned_cases, "completed run manifest contains an unplanned case")
    groups = defaultdict(set)
    for load, _, seed in cases:
        groups[load].add(seed)
    require(cases == {(load, tau, seed) for load, seeds in groups.items()
                      for tau in TAUS for seed in seeds}, "incomplete matched time-gap group")
    return {load: sorted(seeds) for load, seeds in groups.items()}


def aggregate(runs_dir, design, *, only_load=None):
    runs, time_bins = {}, defaultdict(list)
    pattern = "load*_tau*_seed*" if only_load is None else f"load{only_load:g}_tau*_seed*"
    for directory in sorted(runs_dir.glob(pattern)):
        info = json.loads((directory / "metadata.json").read_text())
        load, tau, seed = float(info["load"]), float(info["tau"]), int(info["seed"])
        require((info["begin"], info["peak"], info["end"]) == (START, PEAK, END) and
                info["version"].endswith(" 1.24.0"), f"{directory}: run configuration mismatch")
        key = (load, tau, seed)
        require(key not in runs, f"duplicate run {key}")
        hourly, bins = slice_hour(directory)
        diagnostics = info["diagnostics"]
        require(int(diagnostics["teleports"]["total"]) == sum(b["teleports"] for b in bins) and
                int(diagnostics["safety"]["collisions"]) == sum(b["collisions"] for b in bins),
                f"{directory}: safety counters disagree with SUMO run statistics")
        require(int(diagnostics["vehicles"]["inserted"]) == sum(b["inserted"] for b in bins) and
                int(diagnostics["vehicles"]["running"]) == bins[-1]["running_end"],
                f"{directory}: vehicle totals disagree with SUMO run statistics")
        runs[key] = dict(load=load, tau=tau, seed=seed) | {m: hourly[m] for m in MEASURES}
        for b in bins:
            time_bins[load, tau, int(b["begin"])].append(b)

    loads = sorted(design)
    expected = {(load, tau, seed) for load in loads for tau in TAUS for seed in design[load]}
    require(set(runs) == expected, f"unexpected or missing run(s): {sorted(set(runs) ^ expected)}")
    for load in loads:
        for seed in design[load]:
            require(len({runs[load, tau, seed]["scheduled"] for tau in TAUS}) == 1,
                    f"unequal offered demand at load {load} and seed {seed}")
    common_seeds = sorted(set.intersection(*(set(group) for group in design.values())))
    require(bool(common_seeds), "demand comparison requires at least one shared seed")
    response = []
    cells, pairs, effects = [], [], []
    for load, tau in itertools.product(loads, TAUS):
        matched = [runs[load, tau, seed] for seed in common_seeds]
        response_cell = dict(load=load, tau=tau, n=len(matched))
        for m in ("arrived","vehicle_km"):
            values = [run[m] for run in matched]
            response_cell[m] = mean(values)
            response_cell[m+"_min"] = min(values)
            response_cell[m+"_max"] = max(values)
        response.append(response_cell)
        rows = [runs[load, tau, seed] for seed in design[load]]
        cell = dict(load=load, tau=tau, n=len(rows))
        for m in MEASURES:
            cell[m] = mean(r[m] for r in rows)
        for m in ("arrived", "vehicle_km"):
            cell[m + "_min"] = min(r[m] for r in rows)
            cell[m + "_max"] = max(r[m] for r in rows)
        cells.append(cell)
        if tau == TAUS[0]:
            continue
        for m in MEASURES:
            differences, baselines = [], []
            for seed in design[load]:
                base, treated = runs[load, TAUS[0], seed][m], runs[load, tau, seed][m]
                delta = treated - base
                pairs.append(dict(load=load, reference_tau=TAUS[0], tau=tau, seed=seed,
                                  outcome=m, baseline=base, treatment=treated, difference=delta))
                differences.append(delta)
                baselines.append(base)
            effects.append(dict(load=load, reference_tau=TAUS[0], tau=tau, outcome=m,
                                mean_difference=mean(differences), min_difference=min(differences),
                                max_difference=max(differences),
                                pct_of_baseline=(100 * mean(differences) / mean(baselines)
                                                 if mean(baselines) else "")))
    peaks = []
    for tau in TAUS:
        group = [cell for cell in response if cell["tau"] == tau]
        maximum = max(c["arrived"] for c in group)
        for c in group:
            if c["arrived"] == maximum:
                peaks.append(dict(tau=tau, load=c["load"], n=len(common_seeds), seeds=" ".join(map(str,common_seeds)),
                                  mean_arrivals_per_hour=maximum,
                                  boundary=c["load"] in (loads[0], loads[-1])))
    timeline = []
    for (load, tau, begin), group in sorted(time_bins.items()):
        row = dict(load=load, tau=tau, begin=begin, end=begin + BIN)
        for m in ("arrived", "vehicle_km", "scheduled", "inserted", "mean_halting",
                  "mean_running", "mean_waiting", "running_end", "waiting_end"):
            row[m] = mean(c[m] for c in group)
        timeline.append(row)

    return {"runs.csv": [runs[k] for k in sorted(runs)], "cells.csv": cells,
            "paired_runs.csv": pairs, "paired_effects.csv": effects,
            "observed_peaks.csv": peaks, "load_response.csv": response, "time_profile.csv": timeline}


def plot(cells, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import StrMethodFormatter

    loads = sorted({r["load"] for r in cells})
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.05), layout="constrained")
    for ax, (m, label) in zip(axes, (("arrived", "Trips completed (thousands)"),
                                      ("vehicle_km", "Distance driven (thousand vehicle-km)"))):
        for tau, color, marker in zip(TAUS, ("#0072b2", "#d55e00", "#00845e"), ("o", "^", "s")):
            group = [r for r in cells if r["tau"] == tau]
            ys = [r[m] / 1000 for r in group]
            low = [(r[m] - r[m + "_min"]) / 1000 for r in group]
            high = [(r[m + "_max"] - r[m]) / 1000 for r in group]
            ax.errorbar(loads, ys, yerr=[low, high], color=color, label=f"{tau:.1f} s",
                        marker=marker, linewidth=1.6, markersize=5, capsize=3)
        ax.set_xticks(loads, [f"{x:g}×" for x in loads])
        ax.set_xlabel("Private-vehicle demand")
        ax.set_title(label, loc="left", fontsize=11, fontweight="semibold", pad=8)
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:g}"))
        ax.grid(axis="y", alpha=.23)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(title="Target mean gap", frameon=False, loc="lower left", fontsize=8, title_fontsize=8)
    fig.savefig(output, dpi=200, facecolor="white")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=["idm","krauss"], default="idm")
    parser.add_argument("--runs", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--figure", type=Path, default=ROOT / "paper/throughput.png")
    parser.add_argument("--check", action="store_true",
                        help="recompute and compare every derived CSV with the saved file")
    parser.add_argument("--no-figure", action="store_true",
                        help="skip chart generation; only standard-library Python is then required")
    args = parser.parse_args()
    design = completed_design(args.study)
    base = ROOT / ("results/highres" if args.study == "idm" else "results")
    args.output = args.output or base / "derived"
    tables = aggregate(args.runs or base/"runs", design)
    if not args.check:
        args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        destination = args.output / name
        contents = encode_csv(rows)
        if args.check:
            require(destination.read_text() == contents, f"recomputation differs: {destination}")
        else:
            destination.write_text(contents)
    if not (args.check or args.no_figure):
        args.figure.parent.mkdir(parents=True, exist_ok=True)
        plot(tables["load_response.csv"], args.figure)
    print(f"Validated {len(tables['runs.csv'])} runs and {len(tables['cells.csv'])} cells.")


if __name__ == "__main__":
    main()
