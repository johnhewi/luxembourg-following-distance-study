#!/usr/bin/env python3
"""Distinguish the driver action interval from the fixed 10 Hz physics on two rings."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess

from ring import LENGTH, ROOT, field_tracks, network, qualifies, run, summarize, write_csv


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sumo', default='sumo')
    args = p.parse_args()
    executable = shutil.which(args.sumo)
    if not executable or not subprocess.check_output([executable, '--version'], text=True).splitlines()[0].endswith(' 1.24.0'):
        p.error('SUMO 1.24.0 required')
    sumo = Path(executable).resolve()
    work = ROOT / 'work/reaction-ring'
    work.mkdir(parents=True, exist_ok=True)
    network(work, sumo.with_name('netconvert'))
    rows = []
    for case in (1, 2):
        field = field_tracks(case)
        end = int(field[0][0][-1])
        target = summarize(field, end-90, end, include_slow_share=True)
        profiles = [('field', None, target, None)]
        for ballistic, interval in [(False, .1), (True, .1), (True, .5), (True, 1.)]:
            tracks, diagnostics = run(work, sumo, field, 'IDM', 11, action_step=interval if ballistic else None, ballistic=ballistic)
            method = 'ballistic' if ballistic else 'Euler'
            log = (work/'sumo.log').read_text()
            diagnostics['collision_times_s'] = '|'.join(re.findall(r'collision with [^\n]*?time=([\d.]+)',log))
            measurements = summarize(tracks, end-90, end, include_slow_share=True)
            profiles.append((method, interval, measurements, diagnostics))
        for method, interval, metrics, diagnostics in profiles:
            row = dict(case=case, integrator=method, decision_interval_s=interval,
                       seed=11 if diagnostics else None, **metrics,
                       circulation_veh_h=metrics['mean_speed_mps']*len(field)*3600/LENGTH)
            if diagnostics:
                row.update(diagnostics)
                row['meets_criteria'] = (qualifies(row) and all(
                    abs(row[key]/target[key] - 1) <= .3 for key in ('speed_sd_mps','wave_kmh')))
            else:
                row.update(collisions=None, teleports=None, collision_times_s=None, meets_criteria=None)
            rows.append(row)
    write_csv(ROOT/'results/validation/ring_reaction.csv', rows)


if __name__ == '__main__':
    main()
