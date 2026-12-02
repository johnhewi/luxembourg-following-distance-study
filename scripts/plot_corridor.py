#!/usr/bin/env python3
"""Plot occupied space-time cells from the initial-model motorway replay."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    fig, axes = plt.subplots(2, 1, figsize=(7.3,4.4), sharex=True, sharey=True, layout='constrained')
    for ax, tau in zip(axes,(1,2)):
        with (ROOT / f'results/corridor/tau{tau}.csv').open() as src:
            rows = list(csv.DictReader(src))
        data = np.full((29,360), np.nan)
        for r in rows:
            space = int(r['metres_from_merge'])//100+14
            time = int(r['seconds_after_0800'])//10
            data[space,time] = float(r['mean_speed_m_s'])*3.6
        ax.set_facecolor("#eeeeee")
        im = ax.imshow(data, origin='lower', cmap='viridis', vmin=0, vmax=130, aspect='auto',
                       interpolation='nearest', extent=(0,60,-1.4,1.5))
        ax.axhline(0,color='white',lw=.85,ls='--')
        ax.set_ylabel('Road position (km)')
        ax.set_title(f'{tau:.1f} s target gap',loc='left',fontsize=11)
    axes[-1].set_xlabel('Minutes after 08:00, original demand, seed 11')
    fig.colorbar(im, ax=axes, label='Mean speed (km/h)', shrink=.88, extend='max')
    fig.savefig(ROOT / 'paper/corridor.png',dpi=200)
