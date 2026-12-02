#!/usr/bin/env python3
"""Evaluate EIDM and two matched IDM controls using the existing ring benchmarks."""
import argparse
from pathlib import Path
import shutil
import subprocess

from ring import (ROOT, SEEDS, evaluate, field_row, field_tracks, network, summarize,
                  write_csv)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sumo', default='sumo')
    args = parser.parse_args()
    executable = shutil.which(args.sumo)
    if not executable or not subprocess.check_output([executable, '--version'], text=True).splitlines()[0].endswith(' 1.24.0'):
        parser.error('SUMO 1.24.0 required')
    sumo = Path(executable).resolve()
    work = ROOT / 'work/eidm-ring'
    work.mkdir(parents=True, exist_ok=True)
    network(work, sumo.with_name('netconvert'))
    results = []
    for case in (1, 2):
        tracks = field_tracks(case)
        end = int(tracks[0][0][-1])
        observed = summarize(tracks, end - 90, end)
        results.append(field_row(tracks, observed, case))
        for model, accel, decel in [('EIDM', 2.6, 4.5), ('IDM', 2.6, 4.5), ('IDM', .73, 1.67)]:
            for seed in SEEDS:
                row = evaluate(work, sumo, tracks, model, seed, accel, decel, observed, case)
                results.append(row)
                # Collision times are useful for distinguishing startup from later waves.
                log = work / 'sumo.log'
                shutil.copyfile(log, work / f'case{case}_{model}_{accel}_{seed}.log')
                print(f"Case {case} {model} a={accel} seed={seed} passed={row['meets_criteria']}", flush=True)
    dst = ROOT / 'results/validation/ring_eidm.csv'
    dst.parent.mkdir(exist_ok=True, parents=True)
    write_csv(dst, results)


if __name__ == '__main__':
    main()
