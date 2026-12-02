#!/usr/bin/env python3
"""Summarize the 10 Hz IDM city probe panel by run and common probe ID."""
import argparse
import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from run_experiment import draw

ROOT = Path(__file__).resolve().parents[1]
PEAK, END, STEP = 28800, 32400, 0.1
TAUS = (1., 1.5, 2.)


class Driver:
    def __init__(self):
        self.samples = self.moving = self.braking = self.no_leader = 0
        self.acc2 = 0.
        self.gaps = []

    def observe(self, row):
        self.samples += 1
        speed = float(row['speed'])
        if speed < 5.:
            return
        self.moving += 1
        acceleration = float(row['acceleration'])
        self.acc2 += acceleration**2
        self.braking += acceleration <= -2.
        gap = float(row['leaderGap'])
        if row['leaderID'] and 0 <= gap <= 150:
            self.gaps.append(gap/speed)
        else:
            self.no_leader += 1

    def metrics(self):
        return dict(sample_s=self.samples*STEP, moving_s=self.moving*STEP,
                    moving_with_leader_s=len(self.gaps)*STEP,
                    median_gap_s=median(self.gaps) if self.gaps else None,
                    under_1s_fraction=sum(g<1 for g in self.gaps)/self.moving if self.moving else None,
                    under_2s_fraction=sum(g<2 for g in self.gaps)/self.moving if self.moving else None,
                    no_measured_leader_fraction=self.no_leader/self.moving if self.moving else None,
                    acceleration_rms_mps2=math.sqrt(self.acc2/self.moving) if self.moving else None,
                    braking_fraction=self.braking/self.moving if self.moving else None)


def export(path, rows):
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs',type=Path,default=ROOT/'results/highres/runs')
    p.add_argument('--output',type=Path,default=ROOT/'results/highres/panel')
    args=p.parse_args()
    raw, hourly, by_case = [], [], {}
    for meta in sorted(args.runs.glob('*/metadata.json')):
        info=json.loads(meta.read_text())
        if (info['peak'],info['end'],info['step']) != (PEAK,END,STEP):
            raise ValueError(f"Unexpected run geometry in {meta}")
        key=dict(load=info['load'],tau=info['tau'],seed=info['seed'])
        panel={i: Driver() for i in info['probe_ids']}
        # Only original probe IDs can be observed. Scaled-up copies are separate
        # vehicles, and scaled-down runs omit some designated base trips by design.
        scheduled={i for i in panel if info['load']>=1 or draw(i, 'scale')<info['load']*2**64}
        samples=0
        with gzip.open(meta.parent/'probes.csv.gz','rt',newline='') as stream:
            for row in csv.DictReader(stream):
                if not PEAK<=float(row['time'])<END:
                    raise ValueError(f"Time outside measured hour in {meta}")
                if row['id'] not in scheduled:
                    raise ValueError(f"Unscheduled probe {row['id']} in {meta}")
                panel[row['id']].observe(row)
                samples+=1
        if samples!=info['probe_rows'] or not samples:
            raise ValueError(f"Incomplete panel in {meta}")
        pooled=Driver()
        for driver in panel.values():
            for field in ('samples','moving','braking','no_leader','acc2'):
                setattr(pooled,field,getattr(pooled,field)+getattr(driver,field))
            pooled.gaps.extend(driver.gaps)
        hourly.append(key | dict(planned=len(panel), scheduled=len(scheduled),
                                 observed=sum(d.samples>0 for d in panel.values()))
                      | pooled.metrics())
        by_case[info['load'],info['seed'],info['tau']]={i:d.metrics() for i,d in panel.items()}
        raw.extend(key | dict(probe=i, scheduled=int(i in scheduled)) | d.metrics() for i,d in panel.items())

    if not hourly:
        p.error("No completed probe runs")
    matched=[]
    for load,seed in sorted({(k[0], k[1]) for k in by_case}):
        if any((load,seed,t) not in by_case for t in TAUS):
            raise ValueError(f"Missing time-gap condition for {(load, seed)}")
        panels=[by_case[load,seed,t] for t in TAUS]
        if not panels[0].keys() == panels[1].keys() == panels[2].keys():
            raise ValueError("Panel enrollment differs by treatment")
        # Match on identical IDs with at least 10 s of qualifying motion with a measured
        # leader in every treatment. This describes a selected common-support cohort.
        ids=[i for i in panels[0] if all(d[i]['moving_with_leader_s']>=10 for d in panels)]
        for tau,panel in zip(TAUS,panels):
            row=dict(load=load,seed=seed,tau=tau,common_probes=len(ids))
            for field in ('median_gap_s','under_1s_fraction','under_2s_fraction',
                          'no_measured_leader_fraction','acceleration_rms_mps2','braking_fraction'):
                row[field]=mean(panel[i][field] for i in ids) if ids else None
            matched.append(row)
    args.output.mkdir(parents=True,exist_ok=True)
    export(args.output/'by_probe.csv',raw)
    export(args.output/'exposure_weighted_runs.csv',hourly)
    export(args.output/'matched_runs.csv',matched)

if __name__=='__main__':
    main()
