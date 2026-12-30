"""Retrospective positive-case breakdown for the already-seen shard only."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from desktop_measure import digest,hit,need,read_cases,score_labels,source,tree


def explain(item,box):
    bits=item['bits']
    points=item['all_xy'][:64]
    scores=[sum(x*y for x,y in zip(row,tree.STRICT,strict=True)) for row in bits]
    index=tree.pick(scores,2048)
    if box is None:
        return 'negative_stop' if index<0 else 'false'
    reachable=[i for i,p in enumerate(points) if hit([*p,None],box,True)]
    if index>=0:
        return 'hit' if index in reachable else 'wrong'
    if not reachable:
        return 'stop_unreachable'
    titled=[bits[i] for i in reachable if bits[i][0]]
    if not titled:
        return 'stop_no_title'
    typed=[f for f in titled if not f[-2]]
    if not typed:
        return 'stop_type'
    if all(f[-1] for f in typed):
        return 'stop_state'
    need(max(scores)>=2048 and scores.count(max(scores))>=2,'unknown refusal')
    return 'stop_tie'


def run(root):
    seen=json.loads(Path(__file__).with_name('desktop_seen.json').read_bytes())
    need(seen['source']==source.EVAL,'developer shard only')
    items,selected,_=read_cases(root,False,False)
    need(digest(items)==seen['input_digest'] and digest(selected)==seen['selection'],'different cases')
    labels=score_labels(root,False,selected)
    totals=Counter()
    strata={}
    for item,(kind,box) in zip(items,labels,strict=True):
        reason=explain(item,box)
        totals[reason]+=1
        strata.setdefault(kind,Counter())[reason]+=1
    def check(rows,table):
        scored=table['models']['Strict64']
        need(sum(rows.values())==table['n'] and rows['hit']==scored['hit'] and
             rows['wrong']==scored['wrong'] and rows['negative_stop']==scored['stopped'] and
             rows['false']==scored['false_activation'] and
             sum(n for k,n in rows.items() if k.startswith('stop_'))==scored['miss'],'aggregate mismatch')
    check(totals,seen['results']['all_cases'])
    for kind,rows in strata.items():
        check(rows,seen['results']['by_kind'][kind])
    return dict(old_only=source.EVAL,totals=totals,by_kind=strata)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    print(json.dumps(run(parser.parse_args().root),sort_keys=True,indent=2))
