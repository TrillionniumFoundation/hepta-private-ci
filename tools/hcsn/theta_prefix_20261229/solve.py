"""Integer spectral edit. No target samples. Exact comparisons for the discrete search."""
import collections
from fractions import Fraction
from itertools import accumulate,pairwise
import json
from math import ceil,floor
from pathlib import Path
import sys
import tempfile

import numpy as np

from ..theta_q24_20261229.lock import inputs,bits,gate,PUB as FIRST
from ..theta_q24_20261229.kernels import F,Q,N,Native,need,sha
from ..theta_q24_20261229.abel import certificate

PUB=Path(__file__).resolve().parents[3]/"research/hcsn_theta_prefix_20261229"
FREEZE="6169b2fe63be92c91caf7f20c3497cf1f20f8dbe"
LIMIT=3_000_000


def prefix(u):
    return list(accumulate(Fraction(float(v))*Q for v in u))


def radii(c):
    return sorted({abs(t-z) for t in c for z in range(ceil(t-1),floor(t+1)+1)
                   if 0<=z<=Q} | {Fraction(1)})


def interval(c,r):
    if abs(c[-1]-Q)>r:
        return
    lo=list(accumulate((max(0,ceil(t-r)) for t in c[:-1]),max))
    hi=list(accumulate((min(Q,floor(t+r)) for t in reversed(c[:-1])),min))[::-1]
    if all(a<=b for a,b in zip(lo,hi)):
        return lo,hi


def coeffs(x,q,target):
    # All binary64 values are treated as exact dyadic rationals here.
    xs=[Fraction(float(v)) for v in x]
    y=Fraction(float(target))
    scale=max(F,y.denominator,max(a.denominator for a in xs))
    need(scale%F==0,"power of two")
    vals=[int(a*scale) for a in xs]
    alt=[int(a)*(scale//F) for a in q]
    def law(arr):
        return Q*(arr[-1]-int(y*scale)),[a-b for a,b in pairwise(arr)]
    return scale*Q,law(vals),law(alt)


def at_radius(c,r,spec,first,counts):
    box=interval(c,r)
    if box is None:
        counts["infeasible_box"]+=1
        return
    lo,hi=box
    scale,(a,g),(b,h)=spec
    need(min(g+h)>=0,"monotone anchor")
    # We must satisfy max error <=1e-10. Use the exact decimal threshold.
    ceiling=scale//10**10
    fixed=abs(first)
    a+=sum(v*w for v,w in zip(lo,g))
    b+=sum(v*w for v,w in zip(lo,h))
    ng=sum((u-l)*v for l,u,v in zip(lo,hi,g))
    nh=sum((u-l)*v for l,u,v in zip(lo,hi,h))
    order=sorted([i for i in range(len(lo)) if hi[i]>lo[i] and (g[i] or h[i])],
                 key=lambda i:(-max(g[i],h[i]),i))
    current=lo.copy()
    best=None
    def visit(d,a,b,ag,ah):
        nonlocal best
        counts["nodes"]+=1
        if counts["nodes"]>LIMIT:
            raise RuntimeError("budget reached before proof")
        lower=max(0,a,b,-a-ag,-b-ah,fixed)
        if lower>ceiling or (best and lower>best[0]):
            counts["separated"]+=1
            return
        if best and lower==best[0] and tuple(current)>=best[1]:
            counts["tie_pruned"]+=1
            return
        if d==len(order):
            # Zero-gap coordinates can be chosen as the smallest legal extension.
            seq=tuple(accumulate(current,max))
            if any(z>u for z,u in zip(seq,hi)) or any(seq[i]!=current[i] for i in order):
                counts["decreasing"]+=1
                return
            hit=(max(abs(a),abs(b),fixed),seq)
            best=hit if not best else min(hit,best)
            counts["leaves"]+=1
            return
        i=order[d]
        aa=ag-(hi[i]-lo[i])*g[i]
        bb=ah-(hi[i]-lo[i])*h[i]
        for z in range(lo[i],hi[i]+1):
            current[i]=z
            visit(d+1,a+(z-lo[i])*g[i],b+(z-lo[i])*h[i],aa,bb)
        current[i]=lo[i]
    visit(0,a,b,ng,nh)
    return best


def search(u,x,target):
    c=prefix(u)
    spec=coeffs(x[1],bits(x)[1],target[1])
    fixed=(1-Fraction(float(target[0])))*spec[0]
    need(fixed.denominator==1 and np.all(x[0]==1),"mass")
    counts=collections.Counter()
    proof=[]
    for r in radii(c):
        start=counts["nodes"]
        hit=at_radius(c,r,spec,int(fixed),counts)
        proof.append([str(r),counts["nodes"]-start,hit is not None])
        if hit:
            err,seq=hit
            w=np.diff(np.array((0,)+seq+(Q,),dtype="<i8"))
            need(min(w)>=0 and sum(map(int,w))==Q,"simplex")
            return w,dict(radius=str(r),units=float(r),anchor_exact=str(Fraction(err,spec[0])),
                          counts=dict(counts),frontier=proof)
    raise ValueError(dict(no_hit=True,counts=counts))


if __name__=="__main__":
    m,u=inputs(Path(sys.argv[1]))
    x=m.features(np.asarray([0.,.2]))
    w,d=search(u,x,x@m.weights)
    print(d["radius"],d["units"],d["counts"],len(d["frontier"]),certificate(m,u,w))
    print(gate(w,m.weights,x,x@m.weights))
