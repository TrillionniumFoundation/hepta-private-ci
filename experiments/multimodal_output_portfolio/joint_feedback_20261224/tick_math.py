"""Group discrete price changes by absolute slope and parity. Integer errors only."""
from math import sqrt
import numpy as np


def check(ok,label):
    if not ok:
        raise ValueError(label)


def settlement(a,b,par,u,n):
    d,r=np.divmod(a*(n-u)+b*u,n)
    return d+((2*r>n)|((2*r==n)&(((par+d)&1)==1)))


def events(a,b,par,n,stop):
    # Within a group all coordinates jump on the same ticks. The sum of
    # signed starting errors suffices for their exact squared-error changes.
    delta=b-a
    active=delta!=0
    v=np.abs(delta[active])
    keys=2*v+((par[active]+a[active])&1)
    amount=np.bincount(keys)
    bias=np.bincount(keys,weights=(a[active]*np.sign(delta[active]))).astype(np.int64)
    code=np.flatnonzero(amount)
    repeats=((2*(code//2)*stop)//n+1)//2
    code=np.repeat(code,repeats)
    idx=np.arange(len(code),dtype=np.int64)-np.repeat(np.cumsum(repeats)-repeats,repeats)
    den=2*(code//2)
    steps=2*idx+1
    loc,rem=np.divmod(n*steps,den)
    loc+=((rem>0)|(((idx+code)&1)==0))
    flow=2*bias[code]+steps*amount[code]
    take=loc<=stop
    start=int(a@a)
    if not take.any():
        return np.array([0]),np.array([start]),0
    loc,flow=loc[take],flow[take]
    order=np.argsort(loc,kind="stable")
    loc=loc[order]
    k=np.r_[0,np.flatnonzero(np.diff(loc))+1]
    jumps=np.add.reduceat(flow[order],k)
    x=np.r_[0,loc[k]]
    y=np.r_[start,start+np.cumsum(jumps)]
    check(len(x)==len(y) and int(y.min())>=0 and x[1]>0,"events")
    return x,y,len(loc)


def horizon(a,b,w,n):
    # c, i and j are coefficients of the *unrounded* weighted squared error.
    # The moving part of a nearest-integer error has weighted norm at most r.
    d=b-a
    c=float(w@np.sum(a*a,1))
    i=float(w@np.sum(a*d,1))
    j=float(w@np.sum(d*d,1))
    r=.5*sqrt(float(w@np.sum(d!=0,1)))
    cap=(sqrt(c)+r)**2+2.e-12
    if c+2*i+j<=cap:
        return n
    lo,hi=0,n
    while hi-lo>1:
        m=(lo+hi)//2
        u=m/n
        if c+(2*i+j*u)*u<=cap:
            lo=m
        else:
            hi=m
    return hi


def search(a,b,par,w,n,prune=True):
    check(a.shape==b.shape==par.shape and (w>0).all() and len(w)==len(a),"line")
    stop=horizon(a,b,w,n) if prune else n
    table=[events(*row,n,stop)for row in zip(a,b,par,strict=True)]
    points=np.unique(np.concatenate([x for x,_,_ in table]))
    values=np.zeros(len(points))
    for p,(x,y,_) in zip(w,table,strict=True):
        values+=p*y[np.searchsorted(x,points,side="right")-1]
    i=int(values.argmin())
    k=int(points[i])
    e=settlement(a,b,par,k,n)
    score=float(w@np.sum(e*e,1))
    check(abs(score-values[i])<1.e-13 and score<=values[0]+1.e-13,"direct price")
    for pos in [0,n,stop,k]:
        if pos>stop:
            continue
        e=settlement(a,b,par,pos,n)
        expected=[y[x.searchsorted(pos,side="right")-1]for x,y,_ in table]
        check(np.array_equal(np.sum(e*e,1),expected),"exact event")
    return k,score,dict(stop=int(stop),points=len(points),groups=sum(r[-1]for r in table))
