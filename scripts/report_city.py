#!/usr/bin/env python3
"""Write the city results in the manuscript from the checked analysis tables."""
import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results/highres/derived"
PAPER = ROOT / "paper/paper.md"
TAUS = (1.0, 1.5, 2.0)


def read(name):
    with (DATA / name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def replace_region(original, name, value):
    opening = f"<!-- city-{name}-start -->"
    closing = f"<!-- city-{name}-end -->"
    if original.count(opening) != 1 or original.count(closing) != 1:
        raise ValueError(f"Expected a single pair of {name} markers")
    before, region = original.split(opening)
    _, after = region.split(closing)
    return before + opening + value + closing + after


def primary_results(rows, pairs):
    cells = {float(r["tau"]): r for r in rows if float(r["load"]) == 1}
    differences = {
        int(r["seed"]): float(r["difference"])
        for r in pairs
        if float(r["load"]) == 1 and float(r["tau"]) == 2 and r["outcome"] == "arrived"
    }
    if set(differences) != {11, 22, 33} or set(cells) != set(TAUS):
        raise ValueError("Incomplete original-demand comparisons")
    base, long = cells[1.0], cells[2.0]
    delta = mean(differences.values())
    pct = 100 * delta / float(base["arrived"])
    km_pct = 100 * (float(long["vehicle_km"]) / float(base["vehicle_km"]) - 1)
    abstract = (
        "At original city demand, the 10 Hz model averaged "
        f'{float(base["arrived"]):,.0f} destination completions at 1.0 s and '
        f'{float(long["arrived"]):,.0f} at 2.0 s ({pct:+.1f}%, three paired seeds). '
        f"Network distance driven changed by {km_pct:+.1f}%."
    )
    body = [
        "### Replicated city result",
        "",
        "The table gives the three-seed means at the original demand of 25,510 "
        "scheduled peak-hour departures. A vehicle waiting to enter has reached its "
        "scheduled departure time and is still outside the network.",
        "",
        "| Target | Completed trips | Vehicle-km | On road at 08:00 | On road at 09:00 | Waiting to enter at 09:00 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    metrics = ("arrived", "vehicle_km", "running_start", "running_end", "waiting_end")
    for tau in TAUS:
        values = " | ".join(f"{float(cells[tau][m]):,.0f}" for m in metrics)
        body.append(f"| {tau:.1f} s | {values} |")
    intermediate = sorted(
        (int(r["seed"]), float(r["difference"])) for r in pairs
        if float(r["load"]) == 1 and float(r["tau"]) == 1.5 and r["outcome"] == "arrived"
    )
    if [seed for seed, _ in intermediate] != sorted(differences):
        raise ValueError("Incomplete intermediate-gap pairs")
    middle_by_seed = ", ".join(f"{value:+,.0f}" for _, value in intermediate)
    direction = "more" if delta >= 0 else "fewer"
    by_seed = ", ".join(f"{differences[s]:+,.0f}" for s in sorted(differences))
    body.extend([
        "",
        f"At 2.0 s the city completed {abs(delta):,.0f} {direction} trips per hour than "
        f"at 1.0 s ({pct:+.1f}%). The paired changes for seeds 11, 22 and 33 were "
        f"{by_seed} trips. Distance driven changed by {km_pct:+.1f}%, counting trips "
        "still underway when measurement ended. For the smaller change from 1.0 to 1.5 s, "
        f"the three paired trip-count changes were {middle_by_seed}. Three seeds show "
        "the size and variation of these model effects under one demand schedule.",
        "",
        f'The busy motorway merge averaged {float(base["motorway_merge_left"]):,.0f} and '
        f'{float(long["motorway_merge_left"]):,.0f} downstream crossings at 1.0 and 2.0 s. '
        f'The monitored signal approach averaged {float(base["signal_approach_left"]):,.0f} '
        f'and {float(long["signal_approach_left"]):,.0f}. Vehicles can enter the network '
        "directly at the upstream end of that approach, so both entry delays and "
        "downstream service affect its count.",
    ])
    return abstract, "\n".join(body)


def demand_results(rows, responses, peaks):
    response = {(float(r["load"]), float(r["tau"])): float(r["arrived"]) for r in responses}
    scheduled = {float(r["load"]): float(r["scheduled"]) for r in rows}
    if set(scheduled) != {0.5, 0.75, 1, 1.25}:
        raise ValueError("The demand sweep is incomplete")
    body = [
        '<div class="page"></div>',
        "",
        "### How throughput changes with offered demand",
        "",
        "Each comparison in this table uses the same simulation seed (11). The "
        "first column gives the private-vehicle demand multiplier and the resulting "
        "total departures scheduled from 08:00 to 09:00, including buses.",
        "",
        "| Offered load (scheduled vehicles) | Trips at 1.0 s | Trips at 1.5 s | Trips at 2.0 s |",
        "| --- | ---: | ---: | ---: |",
    ]
    for load in sorted(scheduled):
        values = " | ".join(f"{response[load, tau]:,.0f}" for tau in TAUS)
        body.append(f"| {load:.2f}× ({scheduled[load]:,.0f}) | {values} |")
    peak_values = [
        f'{float(r["mean_arrivals_per_hour"]):,.0f} trips at {float(r["load"]):g}× demand '
        f'for the {float(r["tau"]):.1f} s target'
        for r in peaks
    ]
    body.extend([
        "",
        "The highest hourly completion counts observed for each preference were "
        + ", ".join(peak_values) + ". Counts include vehicles that entered before 08:00. "
        "Changing demand during warm-up also changes the queue inherited at 08:00. "
        "A four-point load sweep on one synthetic morning does not identify a maximum "
        "sustainable flow.",
        "",
        "![Trip completions and vehicle-kilometres across the four demand levels](throughput.png)",
        "",
        '<p class="caption"><b>Figure 4.</b> Rush-hour trips and distance driven at '
        'each tested demand. Every point uses seed 11. Connecting lines guide the eye '
        'between the simulated loads.</p>',
    ])
    return "\n".join(body)


def main():
    rows = read("cells.csv")
    abstract, primary = primary_results(rows, read("paired_runs.csv"))
    peaks = read("observed_peaks.csv")
    maxima = {float(r["tau"]): float(r["mean_arrivals_per_hour"]) for r in peaks}
    abstract += (
        " Across four tested demand levels at a common seed, the highest observed hourly "
        f"trip counts were {maxima[1.0]:,.0f} at 1.0 s and {maxima[2.0]:,.0f} at 2.0 s."
    )
    demand = demand_results(rows, read("load_response.csv"), peaks)
    manuscript = replace_region(PAPER.read_text(), "abstract", abstract)
    manuscript = replace_region(manuscript, "results", "\n\n" + primary + "\n\n" + demand + "\n\n")
    PAPER.write_text(manuscript)


if __name__ == "__main__":
    main()
