"""Independent dyadic reconstruction of fixed-head rank-four obstructions."""
from fractions import Fraction as Q
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys
from threadpoolctl import threadpool_limits
from .residual_rank import design,request,require
from .residual2355 import REV

CHAIN = '2c586f5c46ae73c95e2985596fec7a74f7fec24d'
MINOR = 'a40c96bb3dcfd35d4e5b9fcf46e73945d87fd1cd9c9bd758909ff1ccc342ec35'


def checker(module):
    require(sha256(module.read_bytes()).hexdigest()==MINOR,"public checker")
    spec = importlib.util.spec_from_file_location("rank_checker",module)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj.obstruction


def lift(mat):
    rows = [[float(v).as_integer_ratio() for v in r] for r in mat]
    q = max(d for r in rows for n,d in r)
    return [[n*(q//d) for n,d in r] for r in rows],q


def gram(u,v):
    a,p = lift(u)
    b,q = lift(v)
    return [[Q(dot(x,y),p*q) for y in b] for x in a]


def dot(x,y):
    return sum(i*j for i,j in zip(x,y,strict=True))


def select(rows,i):
    # Greedy independent rows chosen with rational projections, never SVD.
    bank = {k:r for k,r in enumerate(rows) if k!=i}
    seq = []
    for _ in range(4):
        k = max(bank,key=lambda j:dot(bank[j],bank[j]))
        seq.append(k)
        pivot = bank.pop(k)
        norm = dot(pivot,pivot)
        require(norm>0,"not independent")
        for j,row in bank.items():
            w = dot(row,pivot)/norm
            bank[j] = [a-w*b for a,b in zip(row,pivot,strict=True)]
    return seq+[i]


def one(g,task,obstruction):
    a,b,c,w = g["params"]
    low = gram(g["u"],a)
    top = gram(w,b.T)
    linear = gram(g["u"],w)
    base = [[val+Q(float(c[j]))+dot(low[i],top[j]) for j,val in enumerate(row)]
            for i,row in enumerate(linear)]
    max_abs = max(abs(val-Q(float(g["base"][i,j]))) for i,row in enumerate(base)
                  for j,val in enumerate(row))
    require(max_abs<Q(1,10**10),"reference")
    result = []
    for i in range(8):
        f,j,_ = request(g["base"],i,task)
        y = [row.copy() for row in base]
        if task=="semantic":
            col,edited = 0,Q(-1 if base[i][0]>=0 else 1)
        else:
            best = max(range(7),key=lambda k:base[i][k])
            col,edited = (best+1)%7,base[i][best]+1
        require(col==j and abs(Q(float(f[i,j]))-edited)<Q(1,10**10),"target")
        y[i][j] = edited
        need = [[score-v-Q(float(bias)) for score,v,bias in zip(row,r,c,strict=True)]
                for row,r in zip(y,linear,strict=True)]
        # 100x desired tolerance also covers discrepancy of double reference.
        margin = [[Q(1,100)+abs(v)*Q(1,1000) for v in row] for row in y]
        rows,cols = select(low,i),select(top,j)
        tag,bound = obstruction(4,rows,cols,need,margin)
        require(tag=="excluded" and 0<bound<1,"not certified")
        result.append(dict(i=i,j=j,rows=rows,cols=cols,ratio=str(bound)))
    return dict(items=result,ref_max=float(max_abs))


def run(repo,module):
    obs = checker(module)
    cases = [dict(seed=s,task=t,protected=p,**one(design(repo,s,t,p),t,obs))
             for s in (731,732,733) for t in ("semantic","skill") for p in (False,True)]
    bounds = [Q(i["ratio"]) for g in cases for i in g["items"]]
    return dict(hepta=REV,chain=CHAIN,module=MINOR,cases=cases,n=len(bounds),
                scale=100,worst=float(max(bounds)),min=float(min(bounds)),real_arithmetic_only=True)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
