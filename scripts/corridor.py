#!/usr/bin/env python3
"""Observe the busy LuST motorway merge at high spatial and temporal resolution."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

from run_experiment import BEGIN, DATA, END, PEAK, ROOT, STEP, make_routes, make_types, read_vehicles

EDGES = ('-31622#6', '-31622#7-AddedOnRampEdge', '-31622#7')
TAUS = (1, 2)
SEED = 11
PERIOD, WIDTH = 10, 100
OUT = ROOT / 'results/corridor'
WORK = ROOT / 'work/corridor'


def extract(tau):
    root = ET.parse(DATA / 'lust.net.xml').getroot()
    edges = {e.get('id'): e for e in root.findall('edge')}
    lanes = {}
    start = -float(edges[EDGES[0]].find('lane').get('length'))
    for edge in EDGES:
        for lane in edges[edge].findall('lane'):
            lanes[lane.get('id')] = start
        start += float(edges[edge].find('lane').get('length'))
    folder = WORK / f'tau{tau}'
    accum = defaultdict(lambda: [0.0, 0])
    with gzip.open(folder / 'positions.xml.gz', 'rb') as stream:
        for tag, node in ET.iterparse(stream, events=('start', 'end')):
            if tag == 'start' and node.tag == 'timestep':
                moment = float(node.get('time'))
                time_bin = int((moment - PEAK) // PERIOD) * PERIOD
            elif tag == 'end' and node.tag == 'vehicle' and PEAK <= moment < END and node.get('lane') in lanes:
                position = lanes[node.get('lane')] + float(node.get('pos'))
                space_bin = int(position // WIDTH) * WIDTH
                total = accum[time_bin, space_bin]
                total[0] += float(node.get('speed'))
                total[1] += 1
            if tag == 'end':
                node.clear()
    with (OUT / f'tau{tau}.csv').open('w', newline='') as stream:
        w = csv.writer(stream)
        w.writerow(['seconds_after_0800','metres_from_merge','vehicle_samples','mean_speed_m_s'])
        for (t,x), (speed,count) in sorted(accum.items()):
            w.writerow([t, x, count, f'{speed/count:.6f}'])
    summary = ET.parse(folder / 'summary.xml').getroot().findall('step')
    arrivals = {float(s.get('time')):int(s.get('arrived')) for s in summary}
    count = arrivals[END-STEP]-arrivals[PEAK-STEP]
    baseline = ROOT / f'results/runs/load1_tau{tau}_seed{SEED}/bins.csv'
    with baseline.open() as file:
        expected = sum(int(row['arrived']) for row in csv.DictReader(file) if int(row['begin']) >= PEAK)
    if expected != count:
        raise ValueError(f'Instrumented replay arrived {count}, original run {expected}')
    return {'target_tau':tau, 'peak_arrivals':count, 'occupied_bins':len(accum),
            'vehicle_samples':sum(v[1] for v in accum.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sumo', default='sumo')
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--extract-only', action='store_true')
    args = parser.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    executable = shutil.which(args.sumo)
    if not args.extract_only:
        if not executable or not subprocess.check_output([executable, '--version'], text=True).splitlines()[0].endswith(' 1.24.0'):
            parser.error('SUMO 1.24.0 is required')
        make_routes(read_vehicles(BEGIN), 1, WORK / 'cars.rou.xml')
    def replay(tau):
        folder = WORK / f'tau{tau}'
        folder.mkdir(exist_ok=True)
        if not args.extract_only:
            make_types(tau, folder / 'types.xml')
            (folder / 'edges.txt').write_text('\n'.join(EDGES)+'\n')
            extra = [folder / 'types.xml', DATA / 'busstops.add.xml', DATA / 'tll.static.xml']
            cmd = [executable,'-n',str(DATA / 'lust.net.xml'),'-r',str(WORK/'cars.rou.xml'),
                   '-a',','.join(map(str,extra)), '-b',str(BEGIN),'-e',str(END),
                   '--step-length',str(STEP),'--seed',str(SEED),'--time-to-teleport','-1',
                   '--max-depart-delay','-1','--collision.action','warn','--ignore-junction-blocker','20',
                   '--precision','6','--xml-validation','never','--no-step-log',
                   '--summary-output','summary.xml','--fcd-output','positions.xml.gz',
                   '--fcd-output.filter-edges.input-file','edges.txt','--fcd-output.attributes','id,lane,pos,speed',
                   '--device.fcd.begin',str(PEAK),'--device.fcd.period','2']
            with (folder / 'sumo.log').open('w') as log:
                subprocess.run(cmd,cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
        return extract(tau)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        metadata = list(pool.map(replay,TAUS))
    (OUT/'checks.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(metadata)


if __name__=='__main__':
    main()
