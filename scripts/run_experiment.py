#!/usr/bin/env python3
"""Run the paired LuST experiment on SUMO 1.24.0. All times are seconds after midnight."""
import argparse
import concurrent.futures
import copy
import csv
import hashlib
import itertools
import json
import math
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/lust'
BEGIN, PEAK, END = 25200, 28800, 32400
STEP, PERIOD = 0.5, 300
SEEDS = (11, 22, 33)
OFFSETS = (-0.2, 0.0, 0.2)


def draw(key, purpose):
    digest = hashlib.sha256(f'{purpose}|{key}'.encode()).digest()
    return int.from_bytes(digest[:8], 'big')


def make_types(tau, destination):
    source = ET.parse(DATA / 'vtypes.add.xml').getroot()
    types = ET.Element('additional')
    types.append(source.find("vType[@id='bus']"))
    for original in source.findall('vTypeDistribution/vType'):
        for group, offset in enumerate(OFFSETS):
            variant = copy.deepcopy(original)
            variant.set('id', f'{original.attrib["id"]}_h{group}')
            variant.set('tau', f'{tau + offset:.2f}')
            variant.attrib.pop('probability')
            types.append(variant)
    ET.ElementTree(types).write(destination, encoding='utf-8')


def read_vehicles(begin):
    vehicles = []
    paths = [DATA / 'buslines.rou.xml', *sorted((DATA / 'DUERoutes').glob('*.xml')), DATA / 'transit.rou.xml']
    for path in paths:
        for event, vehicle in ET.iterparse(path):
            if vehicle.tag != 'vehicle':
                continue
            depart = float(vehicle.attrib['depart'])
            if depart >= END:
                break
            if depart >= begin:
                vehicles.append((depart, vehicle))
            else:
                vehicle.clear()
    return vehicles


def make_routes(vehicles, load, destination):
    ordered = []
    scheduled, private_groups = Counter(), Counter()
    for depart, base in vehicles:
        ident = base.attrib['id']
        car = base.attrib['type'] != 'bus'
        copies = 1
        if car:
            whole = math.floor(load)
            copies = whole + int(draw(ident, 'scale') < (load - whole) * 2**64)
        for index in range(copies):
            # Offset additional copies by half a second, retaining the source five-minute bin.
            latest = (math.floor(depart / PERIOD) + 1) * PERIOD - STEP
            when = min(depart + STEP * index, latest)
            vehicle = copy.copy(base)
            vehicle.attrib = dict(base.attrib)
            new_id = ident if index == 0 else f'{ident}~copy{index}'
            vehicle.set('id', new_id)
            vehicle.set('depart', str(when))
            if car:
                group = draw(new_id, 'headway') % len(OFFSETS)
                vehicle.set('type', f'{base.attrib["type"]}_h{group}')
                if when >= PEAK:
                    private_groups[group] += 1
            ordered.append((when, new_id, vehicle))
            scheduled[int(when // PERIOD) * PERIOD] += 1
    with destination.open('wb') as out:
        out.write(b'<routes>\n')
        for _, _, vehicle in sorted(ordered, key=lambda row: row[:2]):
            out.write(ET.tostring(vehicle, encoding='utf-8'))
        out.write(b'</routes>\n')
    return dict(scheduled), dict(private_groups)


def write_csv(path, rows):
    temp = path.with_suffix('.tmp')
    with temp.open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def reduce_run(raw, dest, begin, scheduled, gates, step_length=STEP, end=END, network_monitor=True):
    stats = ET.parse(raw / 'stats.xml').getroot()
    assert float(stats.find('performance').get('end')) == end
    summaries = defaultdict(list)
    for _, step in ET.iterparse(raw / 'summary.xml'):
        if step.tag == 'step':
            summaries[int(float(step.get('time')) // PERIOD) * PERIOD].append(step.attrib.copy())
            step.clear()
    network = {int(float(interval.get('begin'))): interval.find('edge')
               for interval in ET.parse(raw / 'production.xml').getroot().findall('interval')} if network_monitor else {}
    counters = ('arrived', 'inserted', 'ended', 'collisions', 'teleports')
    previous = dict.fromkeys((*counters, 'running', 'waiting'), 0)
    rows = []
    for start in range(begin, end, PERIOD):
        steps = summaries[start]
        last = {key: int(steps[-1][key]) for key in previous}
        assert len(steps) == round(PERIOD / step_length)
        row = {'begin': start, 'end': start + PERIOD,
               'scheduled': scheduled.get(start, 0)}
        for name in counters:
            row[name] = last[name] - previous[name]
        for name in ('running', 'waiting'):
            row[name + '_start'] = previous[name]
            row[name + '_end'] = last[name]
        for name in ('running', 'waiting', 'halting'):
            row['mean_' + name] = round(sum(int(step[name]) for step in steps) / len(steps), 4)
        # The simulator-wide mean speed excludes vehicles at planned stops. Integrate motion
        # once per time step, including unfinished trips and internal junctions.
        speed_sum = sum(
            max(0, float(s['meanSpeed'])) * (int(s['running']) - int(s['stopped']))
            for s in steps
        )
        row['vehicle_km'] = round(speed_sum * step_length / 1000, 6)
        if network_monitor:
            edge = network[start]
            row['edge_vehicle_km'] = round(float(edge.get('sampledSeconds')) * float(edge.get('speed', 0)) / 1000, 6)
        assert row['scheduled'] == row['inserted'] + last['waiting'] - previous['waiting'], (start, row)
        assert last['running'] == previous['running'] + row['inserted'] - row['ended'], (start, row)
        rows.append(row)
        previous = last
    gate_names = {edge: name for name, edge in gates.items()}
    gate_rows = []
    for interval in ET.parse(raw / 'gates.xml').getroot().findall('interval'):
        for edge in interval.findall('edge'):
            record = {'begin': int(float(interval.get('begin'))), 'end': int(float(interval.get('end'))),
                      'gate': gate_names[edge.get('id')], 'edge': edge.get('id')}
            for key in ('left', 'entered', 'departed', 'arrived', 'speed', 'density'):
                record[key] = edge.get(key, '')
            gate_rows.append(record)
    assert len(gate_rows) == len(gates) * len(rows)
    dest.mkdir(parents=True, exist_ok=True)
    write_csv(dest / 'bins.csv', rows)
    write_csv(dest / 'gates.csv', gate_rows)
    return {tag: stats.find(tag).attrib for tag in ('vehicles', 'teleports', 'safety')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sumo', default='sumo')
    parser.add_argument('--loads', type=float, nargs='+', default=[1, 1.5, 2])
    parser.add_argument('--taus', type=float, nargs='+', default=[1, 1.5, 2])
    parser.add_argument('--seeds', type=int, nargs='+', default=SEEDS)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--begin', type=int, default=BEGIN)
    parser.add_argument('--work', type=Path, default=ROOT / 'work')
    parser.add_argument('--output', type=Path, default=ROOT / 'results/runs')
    parser.add_argument('--reduce-only', action='store_true',
                        help='Rebuild compact outputs from a completed raw simulation in --work.')
    parser.add_argument('--resume', action='store_true',
                        help='Skip complete cases in output; use only with identical code and inputs.')
    args = parser.parse_args()
    if args.begin % PERIOD or not 0 <= args.begin <= PEAK or min(args.taus) + min(OFFSETS) < STEP or min(args.loads) <= 0:
        parser.error('Invalid begin, load, or headway')
    sumo = shutil.which(args.sumo)
    if not sumo:
        parser.error('SUMO executable missing')
    sumo = str(Path(sumo).resolve())
    version = subprocess.check_output([sumo, '--version'], text=True).splitlines()[0]
    if not version.endswith(' 1.24.0'):
        parser.error(f'Expected SUMO 1.24.0, found {version}')
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    vehicles = read_vehicles(args.begin)
    schedules, groups = {}, {}
    for load in args.loads:
        schedules[load], groups[load] = make_routes(vehicles, load, work / f'load{load:g}.rou.xml')
    del vehicles
    for tau in args.taus:
        make_types(tau, work / f'tau{tau:g}.add.xml')
    gates = json.loads((ROOT / 'config/gates.json').read_text())

    def run(case):
        load, tau, seed = case
        name = f'load{load:g}_tau{tau:g}_seed{seed}'
        raw, dest = work / name, args.output / name
        raw.mkdir(exist_ok=True)
        if args.resume and (dest / 'metadata.json').exists():
            return
        print(f'START {name}', flush=True)
        started = time.monotonic()
        added = ET.Element('additional')
        ET.SubElement(added, 'edgeData', id='network', file='production.xml', period=str(PERIOD),
                      aggregate='true', withInternal='true', writeAttributes='speed sampledSeconds')
        ET.SubElement(added, 'edgeData', id='gates', file='gates.xml', period=str(PERIOD),
                      edges=' '.join(gates.values()), excludeEmpty='false')
        ET.ElementTree(added).write(raw / 'measures.add.xml')
        extras = [work / f'tau{tau:g}.add.xml', DATA / 'busstops.add.xml', DATA / 'tll.static.xml', raw / 'measures.add.xml']
        cmd = [sumo, '-n', str(DATA / 'lust.net.xml'), '-r', str(work / f'load{load:g}.rou.xml'),
               '-a', ','.join(map(str, extras)), '-b', str(args.begin), '-e', str(END),
               '--step-length', str(STEP), '--seed', str(seed), '--time-to-teleport', '-1',
               '--max-depart-delay', '-1', '--collision.action', 'warn', '--ignore-junction-blocker', '20',
               '--summary-output', 'summary.xml', '--statistic-output', 'stats.xml', '--no-step-log',
               '--precision', '6', '--xml-validation', 'never']
        if not args.reduce_only:
            with (raw / 'sumo.log').open('w') as log:
                subprocess.run(cmd, cwd=raw, stdout=log, stderr=subprocess.STDOUT, check=True)
        diagnostics = reduce_run(raw, dest, args.begin, schedules[load], gates)
        record = dict(load=load, tau=tau, seed=seed, begin=args.begin, end=END,
                      peak=PEAK, version=version, peak_private_groups=groups[load],
                      diagnostics=diagnostics)
        marker = dest / 'metadata.tmp'
        marker.write_text(json.dumps(record, indent=2) + '\n')
        marker.replace(dest / 'metadata.json')
        print(f'DONE {name} {time.monotonic() - started:.1f} s', flush=True)

    # Interleave load/headway cells before repeating seeds.
    cases = [(load, tau, seed) for seed, load, tau in itertools.product(args.seeds, args.loads, args.taus)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run, cases))


if __name__ == '__main__':
    main()
