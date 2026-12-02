#!/usr/bin/env python3
"""Map observed corridor speeds, retaining unobserved space-time cells as missing."""
import argparse
import csv
import gzip
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--highres', action='store_true', help='Use the 10 Hz IDM corridor replays.')
    args = p.parse_args()
    t_width, x_width = (1, 50) if args.highres else (10, 100)
    x_min = -1400
    x_max = 1500
    fig, axes = plt.subplots(2, 1, figsize=(7.3,4.4), sharex=True, sharey=True, layout='constrained')
    congestion = []
    for ax, tau in zip(axes, (1,2)):
        data = np.full(((x_max - x_min)//x_width, 3600//t_width), np.nan)
        if args.highres:
            file = gzip.open(ROOT/f'results/highres/corridor/tau{tau}-cells.csv.gz','rt')
        else:
            file = (ROOT/f'results/corridor/tau{tau}.csv').open()
        with file:
            for r in csv.DictReader(file):
                i=(int(r['metres_from_merge'])-x_min)//x_width
                j=int(r['seconds_after_0800'])//t_width
                data[i,j]=float(r['mean_speed_m_s'])*3.6
        if args.highres:
            occupied = int(np.count_nonzero(np.isfinite(data)))
            slow = int(np.count_nonzero(data < 5.0))
            congestion.append((tau, 11, 1, occupied, slow, slow / occupied))
        ax.set_facecolor('#eeeeee')
        im=ax.imshow(data,origin='lower',cmap='viridis',vmin=0,vmax=130,aspect='auto',
                     interpolation='nearest',extent=(0,60,x_min/1000,x_max/1000))
        ax.axhline(0,color='white',lw=.85,ls='--')
        ax.set_ylabel('Road position (km)')
        ax.set_title(f'{tau:.1f} s target gap',loc='left',fontsize=11)
    if args.highres:
        with (ROOT/'results/highres/corridor/slow_cells.csv').open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(['tau_s', 'seed', 'load', 'occupied_cells', 'cells_below_5_kmh', 'fraction'])
            writer.writerows(congestion)
    axes[-1].set_xlabel('Minutes after 08:00, original demand, seed 11')
    fig.colorbar(im,ax=axes,label='Mean speed (km/h)',shrink=.88,extend='max')
    name='corridor-idm.png' if args.highres else 'corridor.png'
    fig.savefig(ROOT/'paper'/name,dpi=240 if args.highres else 200)


if __name__ == '__main__':
    main()
