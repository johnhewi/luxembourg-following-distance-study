#!/usr/bin/env python3
"""Insert verified, numeric city comparisons into the Markdown manuscript."""
import csv
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'results/highres/derived'
PAPER = ROOT/'paper/paper.md'
TAUS = (1.0,1.5,2.0)

def read(name):
    with (DATA/name).open(newline='') as file:
        return list(csv.DictReader(file))

def n(row, col):
    return float(row[col])

def diff_words(change, places=0):
    if abs(change) < 0.5*10**(-places):
        return 'no change'
    return f'{abs(change):,.{places}f} ' + ('more' if change>0 else 'fewer')

def replace_region(original, name, value):
    opening,closing = f'<!-- city-{name}-start -->',f'<!-- city-{name}-end -->'
    if original.count(opening)!=1 or original.count(closing)!=1:
        raise ValueError(f'Missing or repeated {name} markers')
    before, region = original.split(opening)
    _,after = region.split(closing)
    return before + opening + value + closing + after

def main():
    rows = read('cells.csv')
    cells = {float(r['tau']):r for r in rows if float(r['load'])==1.0}
    differences = [r for r in read('paired_runs.csv') if (float(r['load']),float(r['tau']),r['outcome'])==(1.0,2.0,'arrived')]
    assert len(differences)==3 and len(cells)==3
    base, long = cells[1.0],cells[2.0]
    delta = mean(n(r,'difference') for r in differences)
    pct = 100*delta/n(base,'arrived')
    km_pct = 100*(n(long,'vehicle_km')/n(base,'vehicle_km')-1)
    abstract = (f'At the original city demand, three paired 10 Hz runs per setting averaged '
                f'{n(base,"arrived"):,.0f} destination completions at 1.0 s and {n(long,"arrived"):,.0f} at 2.0 s '
                f'({pct:+.1f}%). Network distance driven changed by {km_pct:+.1f}%. '
                'The city comparison estimates the effect of a preferred-gap intervention under fixed routes, signals and demand.')
    body = ['','### Replicated city result','',
            'At the original demand of 25,510 scheduled peak-hour departures, the high-resolution model gave the following means over seeds 11, 22 and 33. Queues outside the network count vehicles that were scheduled to depart but had not yet entered.','',
            '| Target | Completed trips | Vehicle-km | On road at 08:00 | On road at 09:00 | Waiting to enter at 09:00 |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for tau in TAUS:
        r=cells[tau]
        body.append(f'| {tau:.1f} s | {n(r,"arrived"):,.0f} | {n(r,"vehicle_km"):,.0f} | {n(r,"running_start"):,.0f} | {n(r,"running_end"):,.0f} | {n(r,"waiting_end"):,.0f} |')
    per_seed = ', '.join(f'{n(r,"difference"):+,.0f}' for r in sorted(differences,key=lambda r:int(r['seed'])))
    body.extend(['',f'At 2.0 s the model completed {diff_words(delta)} trips per hour on average than at 1.0 s ({pct:+.1f}%). The three individual paired changes were {per_seed} trips in seed order. The same number of vehicles requested entry in corresponding headway treatments. Network production changed by {km_pct:+.1f}%, including the movement of trips still underway at 09:00.','',
                 '### Demand and local flow','',
                 'At the three offered loads, the completed trips below compare seed 11 at every point. Parentheses in the first column give the total trips scheduled during 08:00–09:00, including buses.','',
                 '| Offered load (scheduled vehicles) | 1.0 s | 1.5 s | 2.0 s |',
                 '| --- | ---: | ---: | ---: |'])
    response={(float(r['load']),float(r['tau'])):r for r in read('load_response.csv')}
    for load in sorted({k[0] for k in response}):
        sched=n(next(r for r in rows if float(r['load'])==load),'scheduled')
        body.append(f'| {load:.2f}× ({sched:,.0f}) | ' + ' | '.join(f'{n(response[load,t],"arrived"):,.0f}' for t in TAUS) + ' |')
    peaks = ['%s s at %s× demand (%s trips)'%(r['tau'],r['load'],f'{n(r,"mean_arrivals_per_hour"):,.0f}') for r in read('observed_peaks.csv')]
    body.extend(['','The highest measured hourly values on this finite grid were ' + ', '.join(peaks) +
                 '. The load profile is time-varying, so a peak-hour count can include vehicles discharged from the previous hour and leave a residual queue. These data do not establish a maximum sustainable flow.','',
                 f'The busy motorway merge averaged {n(base,"motorway_merge_left"):,.0f} and {n(long,"motorway_merge_left"):,.0f} downstream crossings for the 1.0 and 2.0 s targets at the original demand. The monitored signal approach gave {n(base,"signal_approach_left"):,.0f} and {n(long,"signal_approach_left"):,.0f}. Its upstream endpoint is a source edge. Reduced flow there can reflect both constrained entry and slower downstream service.',''])
    manuscript=PAPER.read_text()
    manuscript=replace_region(manuscript,'abstract',abstract)
    manuscript=replace_region(manuscript,'results','\n'+'\n'.join(body)+'\n')
    PAPER.write_text(manuscript)

if __name__ == '__main__':
    main()
