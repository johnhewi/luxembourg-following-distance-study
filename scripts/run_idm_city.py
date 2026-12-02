#!/usr/bin/env python3
"""10 Hz city experiment using the Intelligent Driver Model for private vehicles."""
import argparse
import concurrent.futures
import csv
import gzip
import io
import json
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

from run_experiment import BEGIN, DATA, END, PEAK, PERIOD, ROOT, draw, make_routes, make_types, read_vehicles, reduce_run

STEP = 0.1
IDM = {'carFollowModel': 'IDM', 'accel': '0.73', 'decel': '1.67', 'delta': '4', 'stepping': '0.1'}


def assign_idm(tau, path):
    make_types(tau, path)
    types = ET.parse(path)
    for car in types.findall('vType'):
        if car.get('vClass') == 'passenger':
            car.attrib.pop('sigma', None)
            car.attrib.update(IDM)
    types.write(path, encoding='utf-8')


def select_probes(vehicles):
    # Preselect three source private trips per five-minute bin by a hash independent
    # of headway, demand expansion, realized travel times or any traffic outcome.
    bins = defaultdict(list)
    for start, car in vehicles:
        if car.get('type') != 'bus' and start >= PEAK - 1800:
            ident = car.get('id')
            bins[int(start // PERIOD)].append((draw(ident, 'probe'), ident))
    return [ident for k in sorted(bins) for _, ident in sorted(bins[k])[:3]]


def export_probes(raw, destination):
    fields = ['time', 'id', 'lane', 'pos', 'speed', 'acceleration', 'leaderID', 'leaderGap', 'leaderSpeed']
    rows = 0
    with gzip.open(raw, 'rb') as stream, destination.open('wb') as sink:
        with gzip.GzipFile(filename='', fileobj=sink, mode='wb', mtime=0) as compressed:
            with io.TextIOWrapper(compressed, newline='') as text:
                writer = csv.writer(text)
                writer.writerow(fields)
                for event, node in ET.iterparse(stream, events=('start', 'end')):
                    if event == 'start' and node.tag == 'timestep':
                        stamp = node.get('time')
                    elif event == 'end' and node.tag == 'vehicle':
                        writer.writerow([stamp] + [node.get(key, '') for key in fields[1:]])
                        rows += 1
                    if event == 'end':
                        node.clear()
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sumo', default='sumo')
    p.add_argument('--loads', type=float, nargs='+', default=[1])
    p.add_argument('--taus', type=float, nargs='+', default=[1, 1.5, 2])
    p.add_argument('--seeds', type=int, nargs='+', default=[11])
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--work', type=Path, default=ROOT / 'work/idm-city')
    p.add_argument('--output', type=Path, default=ROOT / 'results/highres/runs')
    p.add_argument('--end', type=int, default=END, help='Shorten run for a timing smoke; use separate output.')
    args = p.parse_args()
    sumo = shutil.which(args.sumo)
    if not sumo or not (BEGIN < args.end <= END and args.end % PERIOD == 0):
        p.error('Provide SUMO 1.24.0 and a valid end time on the 300-s grid.')
    sumo = str(Path(sumo).resolve())
    version = subprocess.check_output([sumo, '--version'], text=True).splitlines()[0]
    if not version.endswith(' 1.24.0'):
        p.error(f'Expected SUMO 1.24.0, found {version}')
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    gates = json.loads((ROOT / 'config/gates.json').read_text())
    vehicles = read_vehicles(BEGIN)
    probes = select_probes(vehicles)
    schedules, histograms = {}, {}
    for load in args.loads:
        schedules[load], histograms[load] = make_routes(vehicles, load, work / f'load{load:g}.rou.xml')
    del vehicles
    for tau in args.taus:
        assign_idm(tau, work / f'tau{tau:g}.add.xml')

    def run(case):
        load, tau, seed = case
        name = f'load{load:g}_tau{tau:g}_seed{seed}'
        raw = work / name
        dest = args.output / name
        raw.mkdir(exist_ok=True)
        print(f'START {name}', flush=True)
        added = ET.Element('additional')
        ET.SubElement(added, 'edgeData', id='gates', file='gates.xml', period=str(PERIOD),
                      edges=' '.join(gates.values()), excludeEmpty='false')
        ET.ElementTree(added).write(raw / 'measures.add.xml')
        extra = [work / f'tau{tau:g}.add.xml', DATA / 'busstops.add.xml', DATA / 'tll.static.xml', raw / 'measures.add.xml']
        cmd = [sumo, '-n', str(DATA / 'lust.net.xml'), '-r', str(work / f'load{load:g}.rou.xml'),
               '-a', ','.join(map(str, extra)), '-b', str(BEGIN), '-e', str(args.end),
               '--step-length', str(STEP), '--seed', str(seed), '--time-to-teleport', '-1',
               '--max-depart-delay', '-1', '--collision.action', 'warn', '--ignore-junction-blocker', '20',
               '--summary-output', 'summary.xml', '--statistic-output', 'stats.xml', '--no-step-log',
               '--fcd-output', 'panel.xml.gz', '--device.fcd.explicit', ','.join(probes),
               '--device.fcd.probability', '0', '--device.fcd.deterministic', 'true',
               '--device.fcd.begin', str(PEAK), '--device.fcd.period', str(STEP),
               '--fcd-output.max-leader-distance', '150',
               '--fcd-output.attributes', 'id,lane,pos,speed,acceleration,leaderID,leaderGap,leaderSpeed',
               '--precision', '6', '--xml-validation', 'never']
        started = time.monotonic()
        with (raw / 'sumo.log').open('w') as log:
            subprocess.run(cmd, cwd=raw, stdout=log, stderr=subprocess.STDOUT, check=True)
        diagnostics = reduce_run(raw, dest, BEGIN, schedules[load], gates, step_length=STEP,
                                 end=args.end, network_monitor=False)
        samples = export_probes(raw / 'panel.xml.gz', dest / 'probes.csv.gz')
        record = dict(load=load, tau=tau, seed=seed, begin=BEGIN, end=args.end, peak=PEAK,
                      step=STEP, version=version, idm=IDM, probe_ids=probes, probe_rows=samples,
                      peak_private_groups=histograms[load], diagnostics=diagnostics)
        (dest / 'metadata.json').write_text(json.dumps(record, indent=2) + '\n')
        print(f'DONE {name} {time.monotonic() - started:.1f} s', flush=True)

    cases = [(load, tau, seed) for seed in args.seeds for load in args.loads for tau in args.taus]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, cases))


if __name__ == '__main__':
    main()
