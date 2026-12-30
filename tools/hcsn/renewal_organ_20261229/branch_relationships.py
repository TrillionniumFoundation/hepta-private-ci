"""Validate frozen compare metadata, or independently reconstruct reachability in Git."""
import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import subprocess

ROOT=Path(__file__).parent


def require(value,label):
    if not value:
        raise ValueError(label)


def check(inp,repo=None):
    inventory=ROOT/'branch_heads.json'
    heads=json.loads(inventory.read_text())
    base=heads['main_snapshot']
    refs=heads['heads']
    require(len(set(refs.values()))==len(refs)==258,'inventory')
    data=json.loads(inp.read_text())
    require(data['base']==base and data['inventory_sha256']==sha256(inventory.read_bytes()).hexdigest(),
            'different snapshot')
    rows=data['heads']
    require(set(rows)==set(refs.values()),'missing compare')
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args]).decode().strip()
    for head,r in rows.items():
        require(r['paths_returned']>=r['hcsn_returned']>=0 and
                r['paths_returned']>=r['source_returned']>=0,'counts')
        a,b=r['ahead'],r['behind']
        expected='diverged' if a and b else 'ahead' if a else 'behind' if b else 'identical'
        require(a>=0 and b>=0 and expected==r['status'],'relation')
        require(a or r['merge']==head,'reachable')
        require(b or r['merge']==base,'descendant')
        if repo:
            counts=list(map(int,git('rev-list','--left-right','--count',base+'...'+head).split()))
            require(counts==[b,a],head)
            require(r['merge'] in git('merge-base','--all',base,head).splitlines(),'merge base')
    def tally(block):
        return dict(heads=len(block),status=dict(sorted(Counter(t['status'] for t in block).items())),
            already_reachable=sum(t['ahead']==0 for t in block),
            ahead_nonzero=sum(t['ahead']>0 for t in block),
            different_merge_bases=len(set(t['merge'] for t in block)),
            returned_at_least_300=sum(t['paths_returned']>=300 for t in block),
            may_be_partial=sum(t['partial'] for t in block),
            visible_hcsn_change=sum(t['hcsn_returned']>0 for t in block),
            visible_source_change=sum(t['source_returned']>0 for t in block),
            no_files_returned=sum(t['paths_returned']==0 for t in block))
    return dict(script=sha256(Path(__file__).read_bytes()).hexdigest(),
        data=sha256(inp.read_bytes()).hexdigest(),base=base,all_heads=tally(list(rows.values())),
        research=tally([rows[oid] for key,oid in refs.items() if key.startswith('research/')]),
        method='Compare the pinned base with each stored commit. Optional Git check only tests history.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('captured',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--git-checkout',type=Path)
    a=p.parse_args()
    x=check(a.captured,a.git_checkout)
    with a.output.open('x') as f:
        json.dump(x,f,indent=2)
        f.write('\n')
    print(x['all_heads'],x['research'])
