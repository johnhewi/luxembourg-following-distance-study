"""Compare matched SUMO simulations with a human-driven 22-car ring experiment."""
import argparse
import csv
import hashlib
import itertools
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
from run_experiment import DATA, OFFSETS, SEEDS, draw

SOURCE = ('https://media.githubusercontent.com/media/mathematical-society-of-traffic-flow/'
          'mathematical-society-of-traffic-flow.github.io/'
          '6727d15d2dcdacefe41685e5ace24a2dfcb28727/assets/data/data.zip')
CHECKSUM = '751ec706d55b911e775deeb9436f2c340245883a4b7a567206411a1dcdba6fe4'
LENGTH = 230.0
STEP = 0.1


def field_tracks(case):
    count, duration = {1: (22, 250), 2: (23, 500)}[case]
    dest = ROOT / 'data/field/outdoor.zip'
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(SOURCE, timeout=60) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != CHECKSUM:
            raise ValueError('Incorrect field data checksum')
        dest.write_bytes(content)
    if hashlib.sha256(dest.read_bytes()).hexdigest() != CHECKSUM:
        raise ValueError('Incorrect field data checksum')
    with ZipFile(dest) as archive:
        lines = archive.read(f"case{case}.data").decode().splitlines()
    blocks = '\n'.join(line for line in lines if not line.startswith('#')).strip().split('\n\n')
    tracks = []
    for block in blocks:
        pos, t = np.array([line.split() for line in block.splitlines() if line.strip()], float).T
        if t[0] != 0 or t[-1] != duration:
            raise ValueError('Incomplete field data')
        tracks.append((t, np.unwrap(pos, period=LENGTH)))
    if len(tracks) != count:
        raise ValueError('Unexpected number of tracked drivers')
    return tracks


def summarize(tracks, begin=160, end=250, include_slow_share=False):
    # Compute the same centered one-second position differences in both sources.
    # Empirical observations are 3 Hz, interpolated to analysis times for alignment.
    grid = np.arange(begin + .5, end - .5 + 1e-6, STEP)
    speed = np.array([np.interp(grid+.5, t, x) - np.interp(grid-.5, t, x) for t, x in tracks])
    pos = np.array([np.interp(grid, t, x) for t, x in tracks])
    # A single compact moving slow cluster has coherence near one. A uniform
    # field has no meaningful direction; additionally report coherence and fit.
    weights = np.maximum(speed.mean(axis=0, keepdims=True) - speed, 0.)
    vectors = (weights * np.exp(2j*np.pi*pos/LENGTH)).sum(axis=0)
    coherence = np.abs(vectors) / np.maximum(weights.sum(axis=0), 1e-12)
    angle = np.unwrap(np.angle(vectors)) * LENGTH/(2*np.pi)
    fit = np.polyfit(grid, angle, 1)
    residuals = angle - np.polyval(fit, grid)
    sst = ((angle - angle.mean())**2).sum()
    tail = dict(near_stop_fraction=float((speed<1.).mean())) if include_slow_share else {}
    return dict(mean_speed_mps=speed.mean(), speed_sd_mps=speed.std(axis=1).mean(),
                p05_mps=np.percentile(speed, 5), p95_mps=np.percentile(speed, 95),
                wave_kmh=3.6*fit[0], wave_coherence=np.median(coherence),
                wave_fit_r2=1-(residuals**2).sum()/sst if sst else 0., **tail)


def network(work, netconvert):
    nodes = ET.Element('nodes')
    edges = ET.Element('edges')
    for i,(x,y) in enumerate(((0,0),(100,0),(100,100),(0,100))):
        ET.SubElement(nodes, 'node', id=f'n{i}', x=str(x), y=str(y), type='unregulated')
        ET.SubElement(edges, 'edge', {'id':f'e{i}', 'from':f'n{i}', 'to':f'n{(i+1)%4}',
                      'numLanes':'1', 'speed':'33.33', 'length':str(LENGTH/4)})
    ET.ElementTree(nodes).write(work/'nodes.xml')
    ET.ElementTree(edges).write(work/'edges.xml')
    subprocess.run([netconvert,'-n','nodes.xml','-e','edges.xml','-o','net.xml',
                    '--no-internal-links','true', '--junctions.limit-turn-speed','0'],cwd=work,check=True)
    lane_lengths = [float(l.get('length')) for e in ET.parse(work/'net.xml').getroot().findall('edge')
                    for l in e.findall('lane')]
    assert lane_lengths == [LENGTH/4]*4


def run(work, sumo, field, model, seed, a=.73, b=1.67, tau=1., *, action_step=None, ballistic=False):
    count = len(field)
    end = int(field[0][0][-1])
    x0 = np.array([x[0] % LENGTH for t,x in field])
    v0 = np.array([np.interp(1,t,x)-x[0] for t,x in field])
    routes = ET.Element('routes')
    source = ET.parse(DATA / 'vtypes.add.xml').find(".//vType[@id='passenger1']")
    for i in range(count):
        attrs = dict(source.attrib); attrs.pop('probability')
        attrs.update(id=f't{i}', carFollowModel=model, tau=str(tau+OFFSETS[draw(f'pulse-follower-{i}', 'headway')%3]))
        if model == 'IDM':
            attrs.update(accel=str(a), decel=str(b), delta='4', stepping='.1')
        ET.SubElement(routes, 'vType', attrs)
    for i in range(count):
        idx = int(x0[i]//(LENGTH/4))
        v = ET.SubElement(routes, 'vehicle', id=f'v{i:02}', type=f't{i}', depart='0',
                          departPos=str(x0[i]%(LENGTH/4)), departSpeed=str(max(0,v0[i])),
                          insertionChecks='none')
        ET.SubElement(v,'route',edges=' '.join(f'e{(idx+j)%4}' for j in range(160)))
    ET.ElementTree(routes).write(work/'routes.xml')
    cmd = [sumo,'-n','net.xml','-r','routes.xml','--step-length',str(STEP),'-e',str(end+STEP),
           '--seed',str(seed),'--no-step-log','--fcd-output','fcd.xml','--fcd-output.attributes',
           'id,edge,lane,pos','--precision','6','--statistic-output','stats.xml','--time-to-teleport','-1',
           '--collision.action','warn','--xml-validation','never','--eager-insert']
    if action_step is not None:
        cmd += ['--default.action-step-length', str(action_step)]
    if ballistic:
        cmd.append('--step-method.ballistic')
    with (work/'sumo.log').open('w') as log:
        subprocess.run(cmd, cwd=work,stdout=log,stderr=subprocess.STDOUT,check=True)
    root = ET.parse(work/'stats.xml').getroot()
    safety = dict(collisions=int(root.find('safety').get('collisions')),
                  teleports=int(root.find('teleports').get('total')))
    profiles = [[] for _ in range(count)]
    times = []
    for _, step in ET.iterparse(work/'fcd.xml'):
        if step.tag != 'timestep': continue
        times.append(float(step.get('time')))
        vehicles = step.findall('vehicle')
        if len(vehicles) != count:
            raise ValueError(f'{len(vehicles)} vehicles at {times[-1]}')
        for veh in vehicles:
            edge = int(veh.get('lane').split('_')[0][1:])
            profiles[int(veh.get('id')[1:])].append(edge*LENGTH/4 + float(veh.get('pos')))
        step.clear()
    return [(times,np.unwrap(x,period=LENGTH)) for x in profiles], safety


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--sumo',default='sumo')
    args=p.parse_args()
    sumo=shutil.which(args.sumo)
    if not sumo or not subprocess.check_output([sumo,'--version'],text=True).splitlines()[0].endswith(' 1.24.0'):
        p.error('SUMO 1.24.0 required')
    work=ROOT/'work/field-ring'
    work.mkdir(parents=True,exist_ok=True)
    netconvert=Path(sumo).with_name('netconvert')
    network(work,netconvert)
    out=ROOT/'results/validation'
    out.mkdir(parents=True,exist_ok=True)
    field=field_tracks(1)
    target=summarize(field)
    rows=[field_row(field, target, 1)]
    for model in ('Krauss','IDM'):
        for seed in SEEDS:
            rows.append(evaluate(work,sumo,field,model,seed,.73,1.67,target,1))
    write_csv(out/'ring.csv',rows)

    # Choose parameters using Case 1 only. The full candidate grid is published.
    fit=[]
    for a,b in itertools.product((.4,.6,.73,1.,1.3,1.6,2.), (.75,1.,1.67,2.5,3.5)):
        r=evaluate(work,sumo,field,'IDM',11,a,b,target,1)
        eligible = qualifies(r) and r['wave_kmh'] < 0
        r['eligible_for_fit']=eligible
        r['loss']=sum((r[k]/target[k]-1)**2 for k in ('mean_speed_mps','wave_kmh','speed_sd_mps'))
        fit.append(r)
    eligible=[r for r in fit if r['eligible_for_fit']]
    if not eligible:
        raise ValueError('All Case 1 grid candidates failed the eligibility criteria')
    choice=min(eligible, key=lambda r:r['loss'])
    write_csv(out/'ring_fit.csv',fit)
    print(f"Locked Case 1 choice a={choice['accel']} b={choice['decel']} score={choice['loss']:.3f}",flush=True)
    holdout=field_tracks(2)
    truth=summarize(holdout,410,500)
    check=[field_row(holdout,truth,2)]
    # Include the uncalibrated IDM as a separately identified baseline.
    for a,b in dict.fromkeys(((choice['accel'],choice['decel']),(.73,1.67))):
        for seed in SEEDS:
            check.append(evaluate(work,sumo,holdout,'IDM',seed,a,b,truth,2))
    write_csv(out/'ring_holdout.csv',check)
    print((out/'ring_holdout.csv').read_text())


def qualifies(row):
    return (row['p05_mps'] <= 2 and row['p95_mps'] >= 5 and
            row['wave_coherence'] >= .35 and row['collisions'] == row['teleports'] == 0)


def evaluate(work,sumo,field,model,seed,a,b,target,case):
    tracks,safety=run(work,sumo,field,model,seed,a,b)
    end=int(field[0][0][-1])
    metrics=summarize(tracks,end-90,end)
    row = dict(case=case,model=model,seed=seed,accel=a if model=='IDM' else 2.6,
               decel=b if model=='IDM' else 4.5,**metrics,
               early_speed_sd_mps=summarize(tracks,0,60)['speed_sd_mps'],**safety)
    row['meets_criteria']=(qualifies(row) and
        all(abs(row[k]/target[k]-1)<=.3 for k in ('speed_sd_mps','wave_kmh')))
    return row


def field_row(field,target,case):
    return dict(case=case,model='field',seed='',accel='',decel='',**target,
                early_speed_sd_mps=summarize(field,0,60)['speed_sd_mps'],
                collisions='',teleports='',meets_criteria='')


def write_csv(path,rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__=='__main__':
    main()
