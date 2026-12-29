"""Validate the complete six-thousand-tip index and optional raw snapshot and sources."""
from argparse import ArgumentParser
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

from recheck import load,need,reproduce

HERE=Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(encoding='utf8') as f:
        yield from csv.DictReader(f,delimiter='\t')


def verify(snapshot=None,blobs=None):
    card=json.loads((HERE/'coverage.json').read_bytes())
    rows=[]
    for name,pin in sorted(card['object_tables'].items()):
        need(re.fullmatch(r'tips_\d\d\.tsv',name) and digest(HERE/name)==pin,'tip table')
        rows.extend(table(HERE/name))
    need(all(int(row['id'])==i and row['source'] in ('H','A','T') and
             int(row['refs'])>0 and row['control'] in ('0','1') and
             all(re.fullmatch(r'[a-f0-9]{40}',row[k]) for k in ['commit','tree'])
             for i,row in enumerate(rows)),'row identity')
    commits=[r['commit'] for r in rows]
    roots={r['tree'] for r in rows}
    need(sorted(set(commits))==commits and len(commits)==card['commits']==6061,'tip coverage')
    need(len(roots)==card['roots']==6025,'root coverage')
    seen={r['commit']:int(r['refs']) for r in rows}
    need(sum(seen.values())==card['refs']==6065,'aliases')
    need(sum(seen.values())-len(seen)==card['alias_count'],'alias count')
    need(sum(int(r['control']) for r in rows)==card['controls']==30,'cross-check sample')
    for src in 'HAT':
        sub=[r for r in rows if r['source']==src]
        record=card['coverage'][src]
        need(len(sub)==record['commits'] and sum(int(r['refs']) for r in sub)==record['refs']
             and len({r['tree'] for r in sub})==record['roots'],'source group')
    known={r['tree'] for r in rows if r['source']!='T'}
    new={r['tree'] for r in rows if r['source']=='T'}
    need(len(known)==card['prior_unique_roots'] and len(new&known)==card['roots_reused'],'shared roots')
    if snapshot:
        need(digest(snapshot)==card['snapshot_sha256'],'snapshot fingerprint')
        refs=json.loads(snapshot.read_bytes())
        need(Counter(refs.values())==seen,'branch tip map')
    index=HERE/'evidence.tsv'
    need(digest(index)==card['source_table_sha256'],'case source index')
    sources=list(table(index))
    need(len(sources)==len({r['blob'] for r in sources})==card['source_items'],'source count')
    need(sum(int(r['bytes']) for r in sources)==card['source_bytes'],'source bytes')
    need(all(rows[int(r['commit_id'])]['source']=='T' for r in sources),'evidence outside scope')
    numerical=json.loads((HERE/'counterexample.json').read_bytes())
    need(set(numerical['objects'])<={r['blob'] for r in sources},'numerical identity')
    if blobs:
        for r in sources:
            raw=load(blobs,r['blob'])
            need(len(raw)==int(r['bytes']) and hashlib.sha256(raw).hexdigest()==r['sha256'],'source')
        need(reproduce(blobs,numerical['objects'])==numerical['results'],'case reconstruction')
    print('Verified %d tip commits, %d distinct roots and %d case objects'%(len(rows),len(roots),len(sources)))
    if snapshot:print('Matched branch snapshot and all alias counts')
    if blobs:print('Matched all case sources and reproduced numerical controls')


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('--snapshot',type=Path)
    p.add_argument('--blobs',type=Path)
    args=p.parse_args()
    verify(args.snapshot,args.blobs)
