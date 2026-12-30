"""Exact finite replay of separable changes, derived from aggregate counts only."""
from pathlib import Path
from itertools import product
import json
from hashlib import sha256
P=Path(__file__).resolve().parent

def need(x):
    if not x:raise ValueError('selection identity')


def choose():
    runs=[json.loads((P/(z+'.json')).read_bytes()) for z in ('TEST','DEV')]
    plan=json.loads((P/'WRITES.json').read_bytes())
    n=len(plan['edits'])
    need(n==9 and len({x['row'] for x in plan['edits']})==n)
    for run in runs:
        need([r['role'] for r in run['steps']]==[r['role'] for r in plan['edits']])
    def score(a):
        def one(r):
            return {k:sum(row[k]*x for x,row in zip(a,r['steps'],strict=True)) for k in ['gain','loss','op_gain','op_loss']}
        s=[one(r) for r in runs]
        return dict(active=[i for i,t in enumerate(a) if t],panels=s,
                    delta=[p['gain']-p['loss'] for p in s],op_delta=[p['op_gain']-p['op_loss'] for p in s])
    choices=[score(a) for a in product([0,1],repeat=n)]
    def ranking(x):return (min(x['delta']),sum(x['delta']),-len(x['active']))
    sets={}
    for policy in ('joint','monotone','zero_pair_loss','zero_any_loss'):
        def allowed(x):
            if policy=='monotone':return min(x['op_delta'])>=0
            if policy=='zero_pair_loss':return all(s['loss']==0 for s in x['panels'])
            if policy=='zero_any_loss':return all(s['loss']==s['op_loss']==0 for s in x['panels'])
            return True
        candidates=[x for x in choices if allowed(x)]
        top=max(candidates,key=ranking)
        sets[policy]=dict(feasible=len(candidates),strict_both=sum(min(x['delta'])>0 for x in candidates),best=top)
    return dict(subsets=len(choices),source_order=['TEST','DEV'],options=sets,
                sha256={k:sha256((P/(k+'.json')).read_bytes()).hexdigest() for k in ['WRITES','TEST','DEV']})


if __name__=='__main__':
    print(json.dumps(choose(),sort_keys=True,indent=1))
