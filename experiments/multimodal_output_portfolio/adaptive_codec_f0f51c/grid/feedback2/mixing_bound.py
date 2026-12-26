"""Upper-bound every independent D/S activation probability triple.

Deterministic diagnostic for the published speaker summaries. The gate applies to
a three-model average of J, with randomization integrated before each J.
"""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

from exhaustive import PINS, blocks
from reprice_check import SEEDS


Q=1<<31
MARGIN=16
DEPTH=8
ROOT=Path(__file__).resolve().parent


def ceildiv(x,n):
    return -((-x)//n)


def require(test):
    if not test:
        raise ArithmeticError("certificate precondition")


def load(panel):
    raw=(ROOT/f"panel{panel}_v1.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PINS[panel])
    data=json.loads(raw)
    n=np.array(data["counts"],np.int64)
    require(n.shape==(12,16) and np.all((0<=n)&(n<=512)) and np.all(n.sum(1)<=512))
    rows=np.array(data["rows"],float)
    versions=[]
    for seed in SEEDS:
        x,y=(rows[data["plans"][seed][a]] for a in ("S","D"))
        require(np.array_equal(x[:,4:],y[:,4:]))
        bounds=[]
        for amount in (x[:,:4],y[:,:4]):
            require(np.isfinite(amount).all() and np.all(abs(amount)<=n[:,:4]))
            # Binary scaling of the reported double is exact. Round outwards before weighting.
            u=np.ldexp(amount,31)
            lo=np.floor(u).astype(np.int64)
            hi=np.ceil(u).astype(np.int64)
            bounds.append((lo,hi))
        versions.append((bounds,x[:,:4],y[:,:4]))
    return n,versions


def limits(n,versions,m):
    require(m.dtype==np.int64 and np.all(m>=0) and np.all(m.sum(1)==12))
    nz=m@n[:,:4]
    den=np.maximum(1,nz)
    N=nz.sum(1)
    total=m@n.sum(1)
    require(np.all(N>0))
    endpoints=[]
    for bounds,_,_ in versions:
        intervals=[]
        for left,right in bounds:
            a=(m@left)//den
            b=ceildiv(m@right,den)
            require(np.all((a>=-Q//32)&(a<=b)&(b<=Q//4)))
            intervals.append((a,b))
        (q0,q1),(r0,r1)=intervals
        # T(q)=q(1-q) is increasing on the enforced domain.
        t0=(q0*(Q-q0))//Q
        t1=ceildiv(q1*(Q-q1),Q)
        h0=np.sum(nz*t0,1)//N
        h1=ceildiv(np.sum(nz*t1,1),N)
        require(np.all((h0>=-Q//16)&(h0<=h1)&(h1<=Q//4)))
        # Positive derivative of inner T, signed direction r-q.
        d0=r0-q1
        d1=r1-q0
        low=np.minimum((Q-2*q0)*d0,(Q-2*q1)*d0)//Q
        high=ceildiv(np.maximum((Q-2*q0)*d1,(Q-2*q1)*d1),Q)
        e0=np.sum(nz*low,1)//total
        e1=ceildiv(np.sum(nz*high,1),total)
        require(np.all((e0>=-Q//2)&(e0<=e1)&(e1<=Q//2)))
        # Positive derivative of outer T. Normalization by total already included.
        a=np.minimum((Q-2*h0)*e0,(Q-2*h1)*e0)//Q
        b=ceildiv(np.maximum((Q-2*h0)*e1,(Q-2*h1)*e1),Q)
        require(np.all((a<=b)&(a>=-Q)&(b<=Q)))
        endpoints.append((a,b))
    return np.stack(endpoints,axis=2) # lower/upper, compositions, three models


def exact(n,pair,m):
    # Recheck selected rows as exact rationals representing the published binary floats.
    _,s,d=pair
    parts=[]
    for z in range(4):
        c=int(m@n[:,z])
        if c:
            a,b=[sum(int(w)*Fraction.from_float(float(v)) for w,v in zip(m,mat[:,z]))
                 for mat in (s,d)]
            parts.append((c,a,b))
    h=sum(a*(1-a/c) for c,a,b in parts)/sum(c for c,a,b in parts)
    return (1-2*h)*sum((b-a)*(1-2*a/c) for c,a,b in parts)/int(m@n.sum(1))


def cover(g,w,level):
    mass=int(w.sum())
    needed=(mass-1)//level+2
    require(len(w)==len(g) and np.all(w>0))
    # Rows not negative for *any* vertex can never count towards this sufficient test.
    keep=np.min(g,axis=1)<=-MARGIN
    g,w=g[keep],w[keep]
    triangles=[]
    def visit(a,b,c,depth):
        p=np.stack((a,b,c))
        scale=1<<DEPTH
        require(np.all(p>=0) and np.all(p.sum(1)==scale))
        negative=(np.max(g@p.T,axis=1)<=-MARGIN*scale)
        hits=int(w[negative].sum())
        if hits>=needed:
            triangles.append(dict(vertices=p.tolist(),depth=depth,negative=hits))
            return
        if depth>=DEPTH:
            raise ArithmeticError("inconclusive triangulation")
        require(np.all(p%2==0))
        ab,bc,ca=(a+b)//2,(b+c)//2,(c+a)//2
        for cell in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca)):
            visit(*cell,depth+1)
    visit(*(np.eye(3,dtype=np.int64)*(1<<DEPTH)),0)
    require(sum(4**(DEPTH-t["depth"]) for t in triangles)==4**DEPTH)
    return dict(denominator=level,required=needed,draws=mass,leaves=len(triangles),
                min_negative=min(t["negative"] for t in triangles),triangles=triangles)


def certify(panel):
    n,v=load(panel)
    seed={6:815081,7:815321}[panel]
    level={6:60,7:20}[panel]
    idx=np.random.default_rng(seed).integers(12,size=(32768,12))
    samples=np.stack([(idx==i).sum(1) for i in range(12)],1)
    test=limits(n,v,samples)
    empirical=cover(test[1],np.ones(len(samples),np.int64),level)
    high=[]
    mass=[]
    widest=0
    checks=0
    for m,w in blocks(12):
        low,upper=limits(n,v,m)
        for k,pair in enumerate(v):
            for j in (0,len(m)-1):
                truth=Q*exact(n,pair,m[j])
                require(int(low[j,k])<=truth<=int(upper[j,k]))
                checks+=1
        widest=max(widest,int((upper-low).max()))
        high.append(upper)
        mass.append(w)
    weights=np.concatenate(mass)
    require(int(weights.sum())==12**12 and len(weights)==1352078)
    law=cover(np.vstack(high),weights,level)
    return dict(panel=panel,pin=PINS[panel],sample=empirical,law=law,max_width=widest,exact_checks=checks)


if __name__=="__main__":
    results=[certify(k) for k in (6,7)]
    print(json.dumps(dict(scale=Q,margin=MARGIN,vertex_scale=1<<DEPTH,
                          order=SEEDS,panels=results),sort_keys=True,indent=2))
