"""Hold ring density and initial observations fixed and vary every driver's desired gap."""
import argparse
from pathlib import Path
import shutil
import subprocess

from ring import ROOT, SEEDS, LENGTH, field_tracks, network, run, summarize, write_csv


def totals(case, tau, seed, tracks, safety):
    end = int(tracks[0][0][-1])
    row = summarize(tracks, end - 90, end, include_slow_share=True)
    row['circulation_veh_per_h'] = row['mean_speed_mps'] * len(tracks) * 3600 / LENGTH
    row['coherent_stop_go'] = bool(row['wave_coherence'] >= .35 and row['wave_kmh'] < 0
                                   and row['p05_mps'] <= 2 and row['p95_mps'] >= 5
                                   and row['speed_sd_mps'] >= 1)
    return dict(case=case, source='field' if tau=='' else 'IDM', n=len(tracks),
                tau=tau, seed=seed, **row, **safety)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sumo', default='sumo')
    args=parser.parse_args()
    sumo=shutil.which(args.sumo)
    if not sumo or not subprocess.check_output([sumo,'--version'],text=True).splitlines()[0].endswith(' 1.24.0'):
        parser.error('SUMO 1.24.0 required')
    work=ROOT/'work/field-ring-gap'
    work.mkdir(exist_ok=True,parents=True)
    network(work,Path(sumo).with_name('netconvert'))
    rows=[]
    for case in (1,2):
        observed=field_tracks(case)
        rows.append(totals(case,'','',observed,dict(collisions='',teleports='')))
        for tau in (1.,1.5,2.):
            for seed in SEEDS:
                tracks,safety=run(work,sumo,observed,'IDM',seed,tau=tau)
                rows.append(totals(case,tau,seed,tracks,safety))
    out=ROOT/'results/validation/ring_gap.csv'
    out.parent.mkdir(parents=True,exist_ok=True)
    write_csv(out,rows)
    print(out)


if __name__=='__main__':
    main()
