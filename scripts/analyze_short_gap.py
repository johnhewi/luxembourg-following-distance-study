#!/usr/bin/env python3
"""Summarize the one severe-short-gap run alongside its three fixed seed-11 controls."""
import csv
import gzip
import json
from pathlib import Path
from statistics import mean

from analyze_panel import Driver, export
from analyze_safety import STEP, Probe
from run_experiment import PEAK, END, PERIOD, ROOT

OUT = ROOT / 'results/highres/short-gap'


def read_case(tau):
    directory = (OUT if tau == .5 else ROOT / 'results/highres/runs') / f'load1_tau{tau:g}_seed11'
    meta = json.loads((directory / 'metadata.json').read_text())
    if (meta['load'], meta['seed'], meta['tau'], meta['step'], meta['end']) != (1, 11, tau, STEP, END):
        raise ValueError('Unexpected input case')
    with (directory / 'bins.csv').open() as stream:
        bins = [b for b in csv.DictReader(stream) if int(b['begin']) >= PEAK]
    if [int(b['begin']) for b in bins] != list(range(PEAK, END, PERIOD)):
        raise ValueError('Incomplete measurement window')
    by_id = {i: Driver() for i in meta['probe_ids']}
    ttc = {i: Probe() for i in by_id}
    pooled = Driver()
    with gzip.open(directory/'probes.csv.gz', 'rt', newline='') as stream:
        for sample in csv.DictReader(stream):
            ident = sample['id']
            by_id[ident].observe(sample)
            pooled.observe(sample)
            tick = round(float(sample['time']) / STEP)
            ttc[ident].observe(tick, sample['leaderID'], sample['lane'], float(sample['leaderGap']),
                              float(sample['speed']), float(sample['leaderSpeed']))
    if pooled.samples != meta['probe_rows']:
        raise ValueError('Incomplete sample')
    stats = pooled.metrics()
    record = dict(tau=tau, seed=11, load=1, arrivals=sum(int(r['arrived']) for r in bins),
                  scheduled=sum(int(r['scheduled']) for r in bins), vehicle_km=sum(float(r['vehicle_km']) for r in bins),
                  waiting_end=int(bins[-1]['waiting_end']), running_end=int(bins[-1]['running_end']),
                  peak_collisions=sum(int(r['collisions']) for r in bins), peak_teleports=sum(int(r['teleports']) for r in bins),
                  probe_rows=pooled.samples, moving_s=stats['moving_s'], observed_leader_s=stats['moving_with_leader_s'],
                  median_observed_gap_s=stats['median_gap_s'], pooled_under_1s_fraction=stats['under_1s_fraction'],
                  pooled_braking_fraction=stats['braking_fraction'],
                  ttc_exposure_hours=sum(p.exposure for p in ttc.values())*STEP/3600)
    for threshold, index in [(1.0, 0), (1.5, 1)]:
        episodes = sum(p.episodes[index].count for p in ttc.values())
        record[f'ttc_{threshold:.1f}s_episodes'] = episodes
        record[f'ttc_{threshold:.1f}s_episodes_per_1000h'] = 1000*episodes/record['ttc_exposure_hours']
    return record, {i: p.metrics() for i,p in by_id.items()}


def main():
    cases = [read_case(tau) for tau in (.5, 1., 1.5, 2.)]
    populations = [p for r,p in cases]
    if not all(set(p) == set(populations[0]) for p in populations):
        raise ValueError('Inconsistent driver enrollment')
    common = sorted(i for i in populations[0]
                    if all(p[i]['moving_with_leader_s'] >= 10 for p in populations))
    if not common:
        raise ValueError('No eligible matched drivers')
    for data, panel in cases:
        data['common_probes'] = len(common)
        for metric in ('under_1s_fraction', 'median_gap_s','braking_fraction'):
            data['common_driver_mean_' + metric] = mean(panel[i][metric] for i in common)
    export(OUT/'comparison.csv', [r for r,p in cases])
    export(OUT/'matched_probes.csv',
           [dict(tau=r['tau'], probe=i, **p[i]) for r,p in cases for i in common])


if __name__ == '__main__':
    main()
