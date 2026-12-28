"""Reduction schedules for an SPD ridge system on the original contrast graph."""
from math import acosh,ceil,isfinite,sqrt
import numpy as np

from massive_panel import require

MODES=("cg","paired","chebyshev")
TARGET=1.e-24


def classical(b,apply,reduce):
    r=b.copy()
    p=r.copy()
    x=np.zeros_like(r)
    rr=reduce(float(r@r))[0]
    for k in range(2049):
        if rr<=TARGET:
            return x,k
        require(k<2048,"CG budget")
        q=apply(p)
        den=reduce(float(p@q))[0]
        require(den>0,"CG denominator")
        alpha=rr/den
        x+=alpha*p
        r-=alpha*q
        old,rr=rr,reduce(float(r@r))[0]
        p=r+(rr/old)*p
    raise ValueError("CG limit")


def paired(b,apply,reduce):
    x=np.zeros_like(b)
    r=b.copy()
    for k in range(2049):
        w=apply(r)
        rr,sigma=reduce(float(r@r),float(r@w))
        if rr<=TARGET:
            return x,k
        require(k<2048,"paired budget")
        if k:
            beta=rr/previous
            den=sigma-(beta*beta)*den
            p=r+beta*p
            q=w+beta*q
        else:
            den=sigma
            p=r.copy()
            q=w
        require(den>0 and isfinite(den),"paired denominator")
        alpha=rr/den
        x+=alpha*p
        r-=alpha*q
        previous=rr
    raise ValueError("paired limit")


def degree(low,high,norm):
    require(0<low<=high and all(map(isfinite,(low,high,norm))) and norm>=0,"interval")
    if norm<=1.e-13:
        return 0
    if low==high:
        return 1
    return ceil(acosh(norm*1.e13)/acosh((high+low)/(high-low)))


def chebyshev(b,apply,reduce,lower,upper):
    rr,high=reduce(float(b@b),upper,maximum=True)
    steps=degree(lower,high,sqrt(rr))
    require(steps<=2048,"polynomial budget")
    if not steps:
        return np.zeros_like(b),0
    center=(high+lower)/2
    radius=(high-lower)/2
    x=b/center
    if steps==1:
        return x,steps
    sigma=center/radius
    ratio=1./sigma
    motion=x.copy()
    for _ in range(1,steps):
        residual=b-apply(x)
        rho=1./(2.*sigma-ratio)
        motion=(rho*ratio)*motion+(2.*rho/radius)*residual
        x+=motion
        ratio=rho
    return x,steps


def dispatch(mode,b,apply,reduce,lower,upper):
    require(mode in MODES,"algorithm")
    if mode=="cg":
        x,k=classical(b,apply,reduce)
    elif mode=="paired":
        x,k=paired(b,apply,reduce)
    else:
        x,k=chebyshev(b,apply,reduce,lower,upper)
    r=b-apply(x)
    square=reduce(float(r@r))[0]
    require(isfinite(square) and 0<=square<(2.e-11)**2,"recomputed distributed residual")
    return x,k,sqrt(square)


def budget(mode,k):
    """(matvec rounds, global reductions, total f64 words across all reductions)."""
    if mode=="cg":
        return k+1,2*k+2,2*k+2
    if mode=="paired":
        return k+2,k+2,2*k+3
    require(mode=="chebyshev","schedule")
    return max(1,k),2,3
