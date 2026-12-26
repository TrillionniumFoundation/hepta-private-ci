"""Minimum retained rows for ordered, finite, realizable distributed learning."""
import argparse
from pathlib import Path
import sys,json,hashlib
from time import perf_counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'telecom'))
import run
from intersect import stream,model
from consensus import summary,materialize,Suite,training
from bitfit import pack
import numpy as np

def reduce_sets(edges):
    # An inclusion-minimal family gives exactly the same hitting constraints.
    out=[]
    for v in sorted(set(edges),key=lambda x:(x.bit_count(),x)):
        if not any(v&a==a for a in out):out.append(v)
    return out

def indices(mask):
    while mask:
        b=mask&-mask
        yield b.bit_length()-1
        mask^=b

def problem(x,y,g):
    rows=list(stream(x))
    catalog=[(l,t) for _,l,t in rows]
    targets=list(map(pack,y.T))
    tasks=sorted(map(int,set(g)))
    ids={k:i for i,k in enumerate(tasks)}
    maps=[1<<ids[int(v)] for v in g]
    holders=[pack(g%4==i) for i in range(4)]
    specs=[]
    for panel in [15]+list(range(1,15)):
        present=sum(holders[i] for i in indices(panel))
        codes=[]
        ctr=0
        conflicts=set()
        for label in targets:
            for j,(bits,_,_) in enumerate(rows):
                mask=(bits^label)&present
                if not mask:
                    codes.append(j)
                    break
                conflicts.add(mask)
                ctr+=1
        assert len(codes)==14 and sum(codes)==ctr
        group_all={sum({maps[i] for i in indices(v)}) for v in conflicts}
        reduced=reduce_sets(conflicts)
        groups=reduce_sets(group_all)
        assert all(v for v in conflicts) and all(v for v in groups)
        saved=json.loads((HERE.parent/'telecom/evidence/intersect.json').read_bytes())['panels'][str(panel)]
        assert saved['codes']==codes
        w=model(codes,catalog)
        assert hashlib.sha256(w.astype('<i8').tobytes()).hexdigest()==saved['sha']
        specs.append(dict(panel=panel,codes=codes,tests=ctr,conflicts=len(conflicts),support=reduced,groups=groups))
    return specs,tasks,rows

def solve(edges):
    from scipy.optimize import LinearConstraint,Bounds,milp
    reduced=reduce_sets(edges)
    n=max(v.bit_length() for v in reduced)
    a=np.array([[(v>>j)&1 for j in range(n)] for v in reduced],dtype=float)
    q=milp(np.ones(n),integrality=1,bounds=Bounds(0,1),constraints=LinearConstraint(a,1,np.inf),
            options={'time_limit':20.0,'mip_rel_gap':0})
    take=sum(1<<int(j) for j in np.flatnonzero(q.x>.5))
    assert all(e&take for e in edges)
    r=milp(-np.ones(len(a)),integrality=1,bounds=Bounds(0,1),constraints=LinearConstraint(a.T,0,1),
            options={'time_limit':20.0,'mip_rel_gap':0})
    disjoint=[reduced[int(j)] for j in np.flatnonzero(r.x>.5)]
    assert all(x&y==0 for i,x in enumerate(disjoint) for y in disjoint[:i])
    return dict(count=take.bit_count(),lower=len(disjoint),chosen=list(indices(take)),
        packing=[hex(q) for q in disjoint],solver_optimal=bool(q.success),constraints=[hex(e) for e in reduced])

def run_all(s):
    x,y,g=training(s,groups=True)
    specs,tasks,rows=problem(x,y,g)
    out={}
    for all_subsets in (False,True):
        panels=specs if all_subsets else specs[:1]
        for mode in ('support','groups'):
            edges=[v for spec in panels for v in spec[mode]]
            ans=solve(edges)
            chosen=ans['chosen']
            selected=[i for i in range(len(g)) if (i in chosen if mode=='support' else tasks.index(g[i]) in chosen)]
            obs=sum(1<<i for i in selected)
            recovery=[]
            for spec in specs:
                used=obs & pack(np.array([bool(spec['panel'] & (1<<(int(t)%4))) for t in g]))
                code=[next(i for i,(b,_,_) in enumerate(rows) if not (b^pack(col))&used) for col in y.T]
                if code==spec['codes']:recovery.append(spec['panel'])
            assert all(r['panel'] in recovery for r in panels)
            w=materialize(summary(x[selected],y[selected]),21,14)
            assert w.tolist()==json.loads((HERE.parent/'telecom/evidence/consensus.json').read_bytes())['full']
            ans.update(rows=selected,task_ids=sorted(map(int,set(g[selected]))),recovered=sorted(recovery),
                packed_bytes=(35*len(selected)+7)//8,
                owner_bytes=sum((35*sum(1 for j in selected if g[j]%4==k)+7)//8 for k in range(4)))
            tag=('withdrawal' if all_subsets else 'full')+'_'+mode
            out[tag]=ans
            print(tag,ans['count'],ans['lower'],len(ans['constraints']),len(selected),len(recovery),flush=True,file=sys.stderr)
    return dict(scenarios=out,tasks=tasks,task_per_row=list(map(int,g)),targets=specs)
if __name__=='__main__':
    print(json.dumps(run_all(Suite(sys.argv[1])),sort_keys=True,indent=1))
