#!/usr/bin/env python3
"""Compare a city replay to published observations independently of OS line endings."""
import argparse
import gzip
from itertools import zip_longest
import json
from pathlib import Path


def verify(archive, replay):
    expected = json.loads((archive / 'metadata.json').read_text())
    actual = json.loads((replay / 'metadata.json').read_text())
    if actual != expected:
        raise ValueError('Run configuration or SUMO diagnostics differ.')
    files = ['bins.csv', 'gates.csv']
    if (archive / 'probes.csv.gz').is_file():
        files.append('probes.csv.gz')
    for name in files:
        opener = gzip.open if name.endswith('.gz') else open
        with opener(archive / name, 'rt', newline=None) as recorded, opener(replay / name, 'rt', newline=None) as regenerated:
            for i, (a,b) in enumerate(zip_longest(recorded, regenerated), 1):
                if a != b:
                    raise ValueError(f'{name}: difference at record {i}')
    print('Identical city observations and diagnostics:', archive.name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('replay', type=Path)
    args = parser.parse_args()
    verify(args.archive, args.replay)
