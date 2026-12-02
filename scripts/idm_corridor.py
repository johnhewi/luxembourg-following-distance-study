#!/usr/bin/env python3
"""10 Hz mainline observations in two otherwise identical full-city IDM runs."""
import argparse
import csv
import gzip
import io
import json
import math
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from corridor import EDGES, SEED, TAUS
from run_experiment import BEGIN, DATA, END, PEAK, ROOT, make_routes, read_vehicles
from run_idm_city import STEP, assign_idm

WORK = ROOT / 'work/idm-corridor'
OUT = ROOT / 'results/highres/corridor'
WIDTH = 50


@contextmanager
def gzip_csv(path):
    with path.open('wb') as raw:
        with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as compressed:
            with io.TextIOWrapper(compressed, newline='') as text:
                yield csv.writer(text)


def offsets():
    roads = {e.get('id'): e for e in ET.parse(DATA / 'lust.net.xml').getroot().findall('edge')}
    x = -float(roads[EDGES[0]].find('lane').get('length'))
    lanes = {}
    for edge in EDGES:
        segments = roads[edge].findall('lane')
        for lane in segments:
            lanes[lane.get('id')] = x
        x += float(segments[0].get('length'))
    return lanes


def collect(tau, folder):
    source = ROOT / f'results/highres/runs/load1_tau{tau}_seed{SEED}/bins.csv'
    with source.open() as src:
        estimated = {int(r['begin']):int(r['arrived']) for r in csv.DictReader(src) if int(r['begin'])>=PEAK}
    # Includes the step at end-0.1 s. All 12 five-minute counters must match individually.
    boundary = {}
    for _, step in ET.iterparse(folder/'summary.xml'):
        if step.tag == 'step':
            tick = round(float(step.get('time')) * 10)
            if tick >= PEAK*10-1 and (tick+1) % 3000 == 0:
                boundary[(tick+1)//10] = int(step.get('arrived'))
            step.clear()
    observed = {t:boundary[t+300]-boundary[t] for t in range(PEAK, END, 300)}
    if estimated != observed:
        raise ValueError(f'Instrumented arrival counts differ: expected {estimated}, observed {observed}')
    lanes = offsets()
    OUT.mkdir(parents=True, exist_ok=True)
    total_cells = total_samples = subset = 0
    occupied = defaultdict(lambda:[0.,0])
    attrs = ('id','lane','pos','speed','acceleration','leaderID','leaderGap','leaderSpeed')
    with gzip_csv(OUT / f'tau{tau}-cells.csv.gz') as bins, gzip_csv(OUT / f'tau{tau}-trajectories.csv.gz') as audit:
        bins.writerow(['seconds_after_0800','metres_from_merge','vehicle_samples','mean_speed_m_s'])
        audit.writerow(['time','metres_from_merge',*attrs])
        prev = None
        with gzip.open(folder/'positions.xml.gz', 'rb') as stream:
            for event,node in ET.iterparse(stream, events=('start','end')):
                if event=='start' and node.tag=='timestep':
                    node_time=node.get('time')
                    moment=float(node_time)
                    current=int(moment)-PEAK
                    if prev is not None and current != prev:
                        for x,(v,n) in sorted(occupied.items()):
                            bins.writerow([prev,x,n,f'{v/n:.6f}'])
                        total_cells += len(occupied)
                        occupied.clear()
                    prev=current
                elif event=='end' and node.tag=='vehicle' and node.get('lane') in lanes:
                    x=lanes[node.get('lane')]+float(node.get('pos'))
                    group=occupied[WIDTH*math.floor(x/WIDTH)]
                    group[0]+=float(node.get('speed'))
                    group[1]+=1
                    total_samples+=1
                    if PEAK+1800 <= moment < PEAK+2100:
                        audit.writerow([node_time,f'{x:.5f}',*[node.get(key,'') for key in attrs]])
                        subset+=1
                if event=='end':
                    node.clear()
        for x,(v,n) in sorted(occupied.items()):
            bins.writerow([prev,x,n,f'{v/n:.6f}'])
        total_cells += len(occupied)
    detector_fields = ('id','begin','end','nVehContrib','nVehEntered','speed','occupancy')
    with (OUT/f'tau{tau}-counts.csv').open('w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(detector_fields)
        for _,interval in ET.iterparse(folder/'pch_counts.xml'):
            if interval.tag=='interval' and float(interval.get('begin')) >= PEAK:
                writer.writerow([interval.get(field) for field in detector_fields])
                interval.clear()
    return dict(tau=tau,seed=SEED,load=1,sampling_seconds=STEP,space_bin_m=WIDTH,time_bin_s=1,
                edges=EDGES,peak_arrivals=sum(observed.values()),matched_five_min_bins=len(observed),
                occupied_bins=total_cells,vehicle_samples=total_samples,archived_trajectory_rows=subset)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sumo',default='sumo')
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--extract-only',action='store_true')
    args=p.parse_args()
    WORK.mkdir(parents=True,exist_ok=True)
    sumo=shutil.which(args.sumo)
    if not args.extract_only:
        if not sumo or not subprocess.check_output([sumo,'--version'],text=True).splitlines()[0].endswith(' 1.24.0'):
            p.error('SUMO 1.24.0 required')
        make_routes(read_vehicles(BEGIN),1,WORK/'cars.rou.xml')
    def replay(tau):
        folder=WORK / f'tau{tau}'
        folder.mkdir(exist_ok=True)
        if not args.extract_only:
            assign_idm(tau,folder/'types.xml')
            (folder/'edges.txt').write_text('\n'.join(EDGES)+'\n')
            shutil.copyfile(ROOT/'config/pch_detectors.add.xml',folder/'pch_detectors.add.xml')
            extra=[folder/'types.xml',DATA/'busstops.add.xml',DATA/'tll.static.xml',folder/'pch_detectors.add.xml']
            cmd=[sumo,'-n',str(DATA/'lust.net.xml'),'-r',str(WORK/'cars.rou.xml'),
                 '-a',','.join(map(str,extra)),'-b',str(BEGIN),'-e',str(END),'--step-length',str(STEP),
                 '--seed',str(SEED),'--time-to-teleport','-1','--max-depart-delay','-1',
                 '--collision.action','warn','--ignore-junction-blocker','20','--no-step-log',
                 '--precision','6','--xml-validation','never','--summary-output','summary.xml',
                 '--fcd-output','positions.xml.gz','--device.fcd.probability','1',
                 '--device.fcd.deterministic','true','--device.fcd.begin',str(PEAK),
                 '--device.fcd.period',str(STEP),'--fcd-output.filter-edges.input-file','edges.txt',
                 '--fcd-output.max-leader-distance','150','--fcd-output.attributes',
                 'id,lane,pos,speed,acceleration,leaderID,leaderGap,leaderSpeed']
            print(f'Running corridor replay {tau} s',flush=True)
            with (folder/'sumo.log').open('w') as log:
                subprocess.run(cmd,cwd=folder,stdout=log,stderr=subprocess.STDOUT,check=True)
        return collect(tau,folder)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        metadata=list(pool.map(replay,TAUS))
    (OUT/'checks.json').write_text(json.dumps(metadata,indent=2)+'\n')


if __name__=='__main__':
    main()
