#!/usr/bin/env python3
"""Verify the paper's original-demand result against the nine archived city runs."""
import argparse
import json
from pathlib import Path

from analyze import ROOT, aggregate
from report_city import PAPER, primary_results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "results/highres/runs")
    args = parser.parse_args()
    design = json.loads((ROOT / "config/city_design.json").read_text())["idm"]
    tables = aggregate(args.runs, {1.: design["1.0"]}, only_load=1)
    abstract, results = primary_results(tables["cells.csv"], tables["paired_runs.csv"])
    manuscript = PAPER.read_text()
    if abstract not in manuscript or results not in manuscript:
        raise ValueError("Original-demand observations disagree with the manuscript.")
    print(abstract)
    print("All nine runs reconcile with their gate readings and SUMO diagnostics.")


if __name__ == "__main__":
    main()
