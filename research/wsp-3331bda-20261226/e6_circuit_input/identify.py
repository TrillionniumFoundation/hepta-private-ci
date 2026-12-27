"""Anonymous hidden taps and a scalar invariant. No healthy tensor access."""
from pathlib import Path
import sys,itertools
import numpy as np
from collections import defaultdict
from typing import NamedTuple
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'e6_circuit_trace'))
from base import arrays,mapping,alg

CROSS=alg.CROSS
DOSES=[m for m in range(-8,9)if m]
WORDS=[(k,m)for k in range(86)for m in DOSES if not(k==6 and m%2==0)]
ALTER=np.array(WORDS,dtype=np.int64)
KEY,MUL=ALTER.T
SAMPLES=36
ALLOWANCE=2


class Tap(NamedTuple):
    code:np.ndarray
    kept:np.ndarray
    bits:int


class Patch(NamedTuple):
    bridge:tuple
    row:int
    col:int
    numerator:int


def joined(network):
    w,b,v,d=arrays(network)
    return np.column_stack((w,b))


def apply(network,plan):
    p=joined(network)
    _,_,v,d=arrays(network)
    left,right=plan.bridge
    p[:,[left,right]]=p[:,[right,left]]
    p[plan.row,plan.col]+=plan.numerator/32
    return mapping(p[:,:85],p[:,85],v,d)


def predict(t,X):
    a,b=CROSS.T
    base=t@X.T
    return base[None,:,:]+(t[:,a]-t[:,b]).T[:,:,None]*(X[:,b]-X[:,a]).T[:,None,:]


def encode(values,bits):
    z=values*(1<<bits)
    if not np.isfinite(z).all()or np.max(abs(z))>=2**52:raise ValueError('range')
    return np.rint(z).astype(np.int64)


def fits(predicted,tap):
    if tap.code.dtype!=np.int64 or tap.kept.dtype!=bool or np.count_nonzero(~tap.kept)>1:
        raise ValueError('invalid measurement')
    if np.max(tap.code)>2**52 or np.min(tap.code)<-2**52:raise ValueError('bad diagnostic range')
    code=encode(predicted,tap.bits)
    return np.sum((abs(code-tap.code)>ALLOWANCE)&tap.kept,axis=-1)<=1


def matches(t,X,taps):
    pre=predict(t,X)
    u=abs(pre)
    match=[fits(u,tap)for tap in taps]
    return pre,match


def aligned(roles):
    eligible=[np.flatnonzero(v)for v in roles]
    if any(len(v)==0 for v in eligible):return False
    return any(len(set(labels))==len(labels)for labels in itertools.product(*eligible))


def cross_only(net,X,tap):
    _,mask=matches(joined(net),X,[tap])
    i=np.flatnonzero(np.any(mask[0],axis=1))
    return [tuple(map(int,CROSS[k]))for k in i]


def energy(activations,X):
    total=(activations**2).sum(0)
    dose=X[:,KEY].T*MUL[:,None]/32
    return total,total+(2*activations[:,None,:]+dose[None,:,:])*dose[None,:,:]


def search(net,X,taps,aggregate,allow_defect=True):
    """Retain every possible bridge and full patch, quotient pending aliases."""
    if len(taps)<2 and allow_defect:raise ValueError('need at least two taps')
    if len(taps) not in (1,2,3):raise ValueError('wrong tap count')
    t=joined(net)
    pre,mask=matches(t,X,taps)
    healthy=len(taps)-int(allow_defect)
    possible=np.zeros(len(CROSS),dtype=bool)
    for group in itertools.combinations(range(len(taps)),healthy):
        ok=np.all([np.any(mask[i],axis=-1)for i in group],axis=0)
        for c in np.flatnonzero(ok):
            if aligned([mask[i][c]for i in group]):possible[c]=True
    out=[]
    hits=0
    for c in np.flatnonzero(possible):
        projected=pre[c]
        pair=tuple(map(int,CROSS[c]))
        base,codes=energy(projected,X)
        cases=[(0,0,0)] if fits(base,aggregate)else []
        if allow_defect:
            for j,k in zip(*np.where(fits(codes,aggregate)),strict=True):
                cases.append((int(j),int(KEY[k]),int(MUL[k])))
        hits+=len(cases)
        for j,k,m in cases:
            recovered=projected.copy()
            recovered[j]+=X[:,k]*m/32
            if aligned([fits(abs(recovered),tap)for tap in taps]):
                out.append(Patch(pair,j,k,m))
                if len(out)>=2:return out,int(sum(possible)),hits
    return out,int(sum(possible)),hits


def partial_row(net,code,bits,slots,kept):
    """Only a static cell is readable in one fixed but unknown hidden row."""
    t=joined(net)[:,:85]
    labels=encode(abs(t),bits)
    good=abs(labels[:,slots]-code)<=ALLOWANCE
    totals=np.sum((~good)&kept,axis=1)
    counts=np.broadcast_to(totals,(len(CROSS),48)).copy()
    for j,pos in enumerate(slots):
        if not kept[j]:continue
        idx=np.flatnonzero(np.any(CROSS==pos,axis=1))
        other=CROSS[idx].sum(1)-pos
        counts[idx]+=((abs(labels[:,other]-code[j])>ALLOWANCE).T.astype(np.int64)-
                      (~good[:,j]).astype(np.int64))
    return [tuple(map(int,CROSS[c]))for c in np.flatnonzero(np.any(counts<=1,axis=1))]
