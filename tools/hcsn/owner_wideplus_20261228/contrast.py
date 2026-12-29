"""Independently vary only the sparse carry and only PRED while holding the exact hidden trace fixed."""
from pack import REPO
from evidence import deno, transition, configuration, require, raw_digest, read
from oracle import header
import argparse
import json
from pathlib import Path


def compare(models):
    detail=[]
    ev,_=deno(REPO,models,detail)
    old,new=bytes.fromhex(ev['head']),bytes.fromhex(ev['head2'])
    held=reset=None
    modes=['temporal','threshold','eligibility','activation','prediction','error','anchor']
    rows=[]
    journal=header(configuration(new,2))
    for n,(x,base,scores,carried) in enumerate(detail,1):
        held=transition(old,n,x,base,held,1)
        if n<=8:
            require(held==carried,'shared parent')
            continue
        delay=detail[7][3]['forecast'] if n==9 else None
        reset=transition(new,n-8,x,scores,reset,2,lag=delay)
        journal+=reset['frame']
        def diff(other):
            state=[max(abs(a-b) for a,b in zip(u,v,strict=True)) for u,v in
                   zip(carried['state'],other['state'],strict=True)]
            state.extend([int(carried['activation']!=other['activation']),
                         max(abs(a-b) for a,b in zip(carried['forecast'],other['forecast'],strict=True)),
                         abs(carried['error']-other['error']),int(carried['after']!=other['after'])])
            return state
        rows.append(dict(n=n,reset=diff(reset),held=diff(held)))
    totals={}
    for kind in ('reset','held'):
        totals[kind]=dict(zip(modes,[dict(diverged=sum(z!=0 for z in v),max=max(v))
             for v in zip(*(r[kind] for r in rows),strict=True)]))
    require(all(totals['held'][m]['diverged']==0 for m in modes[:4]),'unexpected PRED path')
    require(all(totals['reset'][m]['diverged']==0 for m in modes[4:6]),'unexpected predictor path')
    require(totals['reset']['temporal']['diverged']==8 and totals['held']['prediction']['diverged']==8,
            'null ablation')
    prior=json.loads(read(REPO/'research/hcsn_owner_wal_20261228/LINEAGE.json',
        'c97a22050f72647ed8e46af94fec59f456b8810d08b8d1b0c283bea91898c62c'))['generated_journal_digests']
    require(prior.count([ev['first_journal'],raw_digest(journal).hex()])==1,'previous reset archive')
    return dict(reset_confirmed_in_previous_reconstruction=True,scope='Deno historical numerical control, no process call',units=modes,
                differences=rows,summary=totals,reset_journal=raw_digest(journal).hex(),
                carried_journal=ev['calculated_journal'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',type=Path)
    print(json.dumps(compare(parser.parse_args().models),indent=2))
