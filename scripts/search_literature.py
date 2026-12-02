#!/usr/bin/env python3
"""Repeat the Crossref candidate search. Rankings and bibliographic records can change."""
import argparse
import csv
import datetime as dt
import html
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = '2026-12-02'
QUERIES = [
    'traffic flow string instability human drivers car following platoon experiments',
    'tailgating time headway following distance traffic flow capacity stop and go waves',
    'freeway traffic oscillations lane changing merge traffic breakdown bottleneck capacity drop',
    'human driver anticipation reaction delay heterogeneous car following string stability',
    'empirical adaptive cruise control time gap string stability throughput field experiments',
    'jam absorption driving traffic wave damping road traffic field experiment',
    'car following calibration trajectory validation traffic oscillations traffic wave speed',
    'traffic string stability headway urban signal discharge network capacity',
]

def search(query, rows):
    params = dict(filter=f'from-pub-date:2023-01-01,until-pub-date:{CUTOFF}', rows=rows,
                  select='DOI,title,author,published,published-online,container-title,type')
    params['query.bibliographic'] = query
    url = 'https://api.crossref.org/works?' + urlencode(params)
    for attempt in range(4):
        try:
            request = Request(url, headers={'User-Agent':'LuxembourgTrafficStudy/1.0 (research bibliography)'})
            with urlopen(request,timeout=90) as r:
                return json.load(r)['message']['items']
        except OSError:
            if attempt==3: raise
            time.sleep(2 ** attempt)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, default=ROOT/'literature/crossref_candidates.csv')
    p.add_argument('--rows',type=int,default=30)
    args = p.parse_args()
    records = {}
    for i,query in enumerate(QUERIES,1):
        items = search(query,args.rows)
        for rank,item in enumerate(items,1):
            doi = item['DOI'].lower()
            if doi not in records:
                date = item.get('published-online',item['published'])['date-parts'][0]
                records[doi] = {'doi':doi,'online_or_publication_date':'-'.join(str(x).zfill(2) for x in date),
                                'title':html.unescape(' '.join(item.get('title',[]))),
                                'first_author':next(iter(item.get('author',[])),{}).get('family',''),
                                'venue':' '.join(item.get('container-title',[])), 'query_ranks':[]}
            records[doi]['query_ranks'].append(f'{i}:{rank}')
        print(f'Query {i} returned {len(items)} candidates',flush=True)
        time.sleep(.5)
    with args.output.open('w',newline='') as out:
        writer=csv.DictWriter(out, fieldnames=next(iter(records.values())).keys())
        writer.writeheader()
        for _,row in sorted(records.items()):
            writer.writerow(row | {'query_ranks':' '.join(row['query_ranks'])})
    print(f'{len(records)} unique DOI records.')
if __name__=='__main__':
    main()
