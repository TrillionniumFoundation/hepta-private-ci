"""Post-hoc diagnostics of parent logs. No candidate or source data enters synthesis."""
from fractions import Fraction as Q
from itertools import combinations
import json
from policy import replay
from world import ROOT,dump
def reduce_columns(cols):
    # Each column counts observations for one latent type. Track exact column dependencies.
    basis={}
    null=[]
    for i,data in enumerate(cols):
        vec=list(map(Q,data))
        rep=[Q(int(i==j)) for j in range(len(cols))]
        for j,(v,m) in sorted(basis.items()):
            r=vec[j]
            if not r:continue
            vec=[x-r*y for x,y in zip(vec,v)]
            rep=[x-r*y for x,y in zip(rep,m)]
        if not any(vec):
            null.append(rep)
        else:
            j=next(j for j,r in enumerate(vec) if r)
            a=vec[j]
            basis[j]=([x/a for x in vec],[x/a for x in rep])
    return null
def audit(a,b):
    nodes=sorted(set(z['node'] for z in a.values()))
    def cert(z):return int(z['pred'] is not None)
    cases=list(a)
    obs=[([int(v['node']==node) for node in nodes]+[cert(b[k])]) for k,v in a.items()]
    pairs=[(k,p) for k,p in combinations(cases,2) if a[k]['node']==a[p]['node'] and cert(b[k])!=cert(b[p])]
    ambiguous=None
    if pairs:
        l,r=pairs[0]
        assert a[l]['path']==a[r]['path']
        ambiguous=dict(left=l,right=r,parent=a[l]['path'],child=[b[l],b[r]])
    cols=[]
    for i in range(16):
        cols.append([6*x for x in obs[7*i]])
        cols.append(list(map(sum,zip(*obs[7*i+1:7*i+7]))))
    null=reduce_columns([col[:-1] for col in cols])
    for v in null:
        assert sum(v)==0
        for row in zip(*(c[:-1] for c in cols)):assert sum(x*y for x,y in zip(row,v))==0
    changes=[sum(x*w[-1] for x,w in zip(v,cols)) for v in null]
    witness=None
    for delta,v in zip(changes,null):
        if delta:
            w=sum(z for z in v if z>0)
            plus=[max(z,0)/w for z in v]
            minus=[max(-z,0)/w for z in v]
            def summary(profile):
                return dict(weights={str(k):str(z) for k,z in enumerate(profile) if z},
                    child_rate=str(sum(z*c[-1] for z,c in zip(profile,cols))/6))
            witness=[summary(plus),summary(minus)]
            break
    fixed=[]
    for x in range(16):
        p=4 if abs(x-7)>=4 else 1
        fixed.append([(8-p)*s+p*t for s,t in zip(cols[2*x][:-1],cols[2*x+1][:-1])])
    return dict(known_law_rank=16-len(reduce_columns(fixed)),uniform_slot_witness=witness,leaves=len(nodes),arbitrary_slot_nullity=112-len(nodes),pairs=len(pairs),witness=ambiguous,
        uniform_slot_rank=32-len(null),uniform_child_cert_identifiable=not any(changes),
        null_deltas=[str(x) for x in changes])
def run():
    words=[json.loads((ROOT/('G%d.json'%i)).read_bytes())['policies']['adaptive']['words'] for i in range(5)]
    tables=[replay(x) for x in words]
    return [audit(a,b) for a,b in zip(tables,tables[1:])]
if __name__=='__main__':
    report=run()
    dump(ROOT/'IDENTIFIABILITY.json',report)
    for o in report:print({k:v for k,v in o.items() if k!='witness'})
    print(next((x['witness'] for x in report if x['witness']),None))
