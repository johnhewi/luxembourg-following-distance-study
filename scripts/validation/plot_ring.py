"""Draw 22 simulated vehicle trajectories at identical ring density for two time gaps."""
import argparse
from pathlib import Path
import shutil
import subprocess

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
import numpy as np

from ring import ROOT, LENGTH, field_tracks, network, run


def add_tracks(ax, paths, norm):
    for t, x in paths:
        t=np.asarray(t)
        interval=(t>=160)&(t<=250)
        t,x=t[interval],x[interval]
        pos=x%LENGTH
        points=np.column_stack([t,pos])
        segments=np.stack((points[:-1],points[1:]),axis=1)
        continuous=np.abs(np.diff(pos)) < LENGTH/2
        speed=np.diff(x)/np.diff(t)
        lines=LineCollection(segments[continuous],cmap='plasma',norm=norm,linewidth=.9)
        lines.set_array(speed[continuous])
        ax.add_collection(lines)
    ax.set(xlim=(160,250),ylim=(0,LENGTH),xticks=[160,180,200,220,240,250],
           yticks=[0,50,100,150,200,230])
    ax.spines[['top','right']].set_visible(False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sumo',default='sumo')
    args=parser.parse_args()
    sumo=shutil.which(args.sumo)
    if not sumo or not subprocess.check_output([sumo,'--version'],text=True).splitlines()[0].endswith(' 1.24.0'):
        parser.error('SUMO 1.24.0 required')
    work=ROOT/'work/field-ring-plot'
    work.mkdir(parents=True,exist_ok=True)
    network(work,Path(sumo).with_name('netconvert'))
    observed=field_tracks(1)
    fig,axes=plt.subplots(2,1,figsize=(7.2,4.7),sharex=True,layout='constrained')
    norm=Normalize(0,10)
    for ax,tau,title in zip(axes,(1.,2.),
                 ('1.0 s target · stop-and-go wave moves upstream','2.0 s target · slow, nearly uniform motion')):
        tracks,safety=run(work,sumo,observed,'IDM',11,tau=tau)
        assert not any(safety.values())
        add_tracks(ax,tracks,norm)
        ax.set_title(title,loc='left',fontsize=11,fontweight='semibold')
        ax.set_ylabel('Ring position (m)')
    axes[-1].set_xlabel('Simulation time (s)')
    cb=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap='plasma'),ax=axes,
                    ticks=[0,2,4,6,8,10],fraction=.035,pad=.035)
    cb.set_label('Vehicle speed (m/s)')
    fig.savefig(ROOT/'paper/ring.png',facecolor='white',dpi=220)


if __name__=='__main__':
    main()
