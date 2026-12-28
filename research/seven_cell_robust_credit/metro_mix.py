"""Causal distribution over the 462 centers and their already approved actions."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from lineage_arithmetic import sealed_load
from lineage_rule import D,GRID,PAIRS,S,distance
from lineage_source import check,digest

SUPPORT=tuple(product(range(24),range(2),range(2),range(2)))
M=2**20
K=len(GRID)
ROTATE=tuple(GRID.index(w[1:]+w[:1]) for w in GRID)
ZERO=(0,)*K
INVALID=2**64-1


def mass(d):
    return M*D**2//(D**2+d)


def quant(x,y):
    return (x+y//2)//y


def load(native):
    raw=(native/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()=="1b703c7c43435445ba152a534bf84d973c93ba7705a3f4f8dd4d0b3747915e2f")
    here=Path(__file__).resolve().parent
    check((here/"metro_native.json").read_bytes()==raw)
    keep=[]
    ops={}
    for n,item in json.loads(raw)["artifacts"].items():
        check(sha256((here/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        ops.update(sealed_load(native/(n+".so"),item,keep,{n:1 if n=="regmass" else 2}))
    return keep,ops["regmass"],ops["regquant"]


def edges(weight,rounding):
    last=768*D*D
    for x in (0,1,D**2-1,D**2,D**2+1,last-1,last):
        check(weight(x)==mass(x))
    for x in (last+1,INVALID):
        check(weight(x)==INVALID)
    for y in (0,1,2,3,4,M*K-1,M*K,M*K+1,INVALID):
        for x in (0,y//2,max(0,y//2-1),y//2+1,min(y*D,INVALID),min(y*D+1,INVALID),INVALID):
            check(rounding(x,y)==(quant(x,y) if 1<=y<=M*K and x<=D*y else INVALID))


def distribute(history,fn):
    low=min(history)
    return tuple(fn(u-low) for u in history)


def advance(history,item):
    if item["empty"]:
        return history
    step=item["inner"]
    check(len(step)==K and max(step)<=192*D**2 and min(step)>=0)
    return tuple(x+int(y) for x,y in zip(history,step,strict=True))


def combine(weights,used):
    # Combine equal deployable actions before computing their six coefficients.
    freq={}
    for m,j in zip(weights,used,strict=True):
        freq[j]=freq.get(j,0)+m
    b=tuple(sum(v*GRID[j][i] for j,v in freq.items()) for i in range(6))
    w=sum(weights)
    check(0<w<=K*M and min(b)>=0 and sum(b)==6*w)
    return b,w


def evaluate(heads,b,w,rounding):
    return [rounding(sum(a*x for a,x in zip(b,p,strict=True)),w) for p in heads]


def validate(history,weights,used,groups,trace):
    w=sum(weights)
    base=min(history)
    excess=sum(x*(u-base) for x,u in zip(weights,history,strict=True))
    bound=D*D*(M*K-w)
    check(0<=excess<=bound and min(weights)>=M//769 and max(weights)<=M)
    b,_=combine(weights,used)
    audit=dict(center=digest(history),mass=digest(weights),minimum=base,
               excess=excess,upper=bound,b=b,w=w,active=len(set(used)))
    if not trace:
        check(not all(groups))
        return audit
    # Last four blocks. Read only the previously paid scores and unlabeled predictions.
    a=[sum(v for i,h,v in trace if h==j and i>=6) for j in range(6)]
    preds=[row[0] for group in groups[6:] for row in group]
    d=distance(preds)
    sq=6*w*sum(x*v for x,v in zip(b,a,strict=True))
    sq-=sum(b[i]*b[j]*z for (i,j),z in zip(PAIRS,d,strict=True))
    prior=36*w*w*a[0]
    check(0<=sq<=prior)
    errors=[]
    for ps in preds:
        num=sum(v*z for v,z in zip(ps,b,strict=True))
        q=quant(num,w)
        check(0<=q<=D and 2*abs(w*q-num)<=w)
        # Uniform bound for both possible binary labels, without reading either label.
        for target in (0,D):
            diff=abs(w*w*(q-target)**2-(num-target*w)**2)
            check(4*diff<=(4*D+1)*w*w)
            errors.append(diff)
    audit.update(validation=sq,parent=prior,max_absolute=max(errors),n=len(preds))
    return audit
