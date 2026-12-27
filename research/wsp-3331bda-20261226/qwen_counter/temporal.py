"""Exact integer witnesses and rational dual bounds using nested prefix equivalence."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from math import ceil
import json,sys,os
from counter import HERE,encode,sha
from triangles import infer

PAIR=((0,3),(0,1),(0,2),(1,3),(2,3),(1,2))


def states():
    all_rows=set()
    for items in product(range(4),repeat=4):
        all_rows.add(tuple(int(items[i]!=items[j]) for i,j in PAIR))
    assert len(all_rows)==15
    return sorted(all_rows)


def nested():
    def refines(a,b):
        return all(i<=j for i,j in zip(a,b,strict=True))
    return [(a,b,c) for a,b,c in product(states(),repeat=3) if refines(a,b) and refines(b,c)]


def events(x,y,z):
    def novel(row):
        return int(row[0] and row[3] and row[4])
    def cancel(row):
        return int(not row[0] and row[2])
    return dict(first_cancel=cancel(x),persistent_cancel=cancel(x)*(1-z[0]),
                cancel_then_diff=cancel(x)*z[0],cancel_then_novel=cancel(x)*novel(z),
                cancel_then_diff_64=cancel(x)*y[0],
                lost_after_64=(1-y[0])*z[0],
                novel_64=novel(y),novel_128=novel(z),
                newly_novel=(1-novel(y))*novel(z),
                hidden_128=z[2]*(1-z[3]),only_joint=z[0]*(1-z[1])*(1-z[2]),
                single_distance=z[5])


def setup(data):
    info=infer(data)['prefix']['on']
    target=[40]+[v for t in ('16','64','128') for v in info[t]['distances']]
    paths=nested()
    X=[[1]+[v for row in path for v in row[:5]] for path in paths]
    outcomes=[events(*path) for path in paths]
    Y={k:[d[k] for d in outcomes] for k in outcomes[0]}
    return X,target,Y


def propose(X,target,c):
    import numpy as np
    from scipy.optimize import linprog,milp,LinearConstraint,OptimizeWarning
    import warnings
    warnings.filterwarnings('ignore',message='Unrecognized options detected',category=OptimizeWarning)
    A=np.array(X).T
    y=np.array(c,dtype=float)
    lp=linprog(y,A_eq=A,b_eq=target,bounds=(0,None),method='highs',options=dict(threads=1))
    assert lp.success
    witness=np.rint(lp.x).astype(int)
    if not np.array_equal(A@witness,target) or int(witness@y)!=ceil(lp.fun-1e-8):
        m=milp(y,integrality=np.ones(len(c)),constraints=LinearConstraint(A,target,target))
        assert m.success
        witness=np.rint(m.x).astype(int)
    dual=[str(F(x).limit_denominator(100000)) for x in lp.eqlin.marginals]
    return dict(paths=[[i,int(v)] for i,v in enumerate(witness) if v],dual=dual)


def certify(X,target,c,item):
    weights=dict(item['paths'])
    assert len(weights)==len(item['paths'])
    assert all(0<=k<len(c) and type(v) is int and v>0 for k,v in weights.items())
    assert [sum(X[k][j]*v for k,v in weights.items()) for j in range(16)]==target
    cost=sum(c[k]*v for k,v in weights.items())
    dual=list(map(F,item['dual']))
    def dot(x):
        return sum(v*p for v,p in zip(x,dual,strict=True))
    assert all(dot(row)<=val for row,val in zip(X,c,strict=True))
    assert ceil(dot(target))==cost
    return cost


def evaluate(data,certs=None):
    X,target,Y=setup(data)
    stats={}
    answers={}
    for key,y in Y.items():
        answers[key]=[]
        stats[key]=[]
        for j,sign in enumerate([1,-1]):
            c=[v*sign for v in y]
            item=propose(X,target,c) if certs is None else certs[key][j]
            answers[key].append(item)
            stats[key].append(sign*certify(X,target,c,item))
    return dict(source=sha(encode(data)),patterns=len(X),bounds=stats,certificates=answers)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    data=json.loads((HERE/'counter.json').read_bytes())
    dest=HERE/'temporal.json'
    if '--generate' in sys.argv:
        os.environ['OPENBLAS_NUM_THREADS']=os.environ['OMP_NUM_THREADS']='1'
        dest.write_text(json.dumps(evaluate(data),indent=2,sort_keys=True)+'\n')
    report=json.loads(dest.read_bytes())
    assert evaluate(data,report['certificates'])==report
    print(json.dumps(report['bounds'],indent=2))
