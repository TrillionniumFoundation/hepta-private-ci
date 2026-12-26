"""Certified diagonal coefficients for the exact overlapping decision events."""
from fractions import Fraction as F
import numpy as np
from .simultaneous import check,binomial,Q,FULL,B,shown

RADIX=1<<24
UNIT=RADIX**2


def mul(a,b):
    # Exact unsigned coefficients held in nonnegative signed int64 limbs.
    check(a.dtype==b.dtype==np.int64 and min(len(a),len(b))<=4096)
    check(min(int(a.min()),int(b.min()))>=0 and max(int(a.max()),int(b.max()))<=UNIT)
    ah,al=a>>24,a&(RADIX-1)
    bh,bl=b>>24,b&(RADIX-1)
    hh=np.convolve(ah,bh)
    ll=np.convolve(al,bl)
    mixed=np.convolve(ah+al,bh+bl)-hh-ll
    return hh+((mixed+(ll>>24))>>24)


def power(a,m):
    check(type(m) is int and m>0)
    if m==1:
        return a
    b=power(a,m//2)
    r=mul(b,b)
    return mul(r,a) if m%2 else r


def entries(m,b,q,cutoffs,fail):
    check(2<=m<=20 and 1<=b<=4096 and type(fail) is bool)
    check(all(0<k<=(m-1)*b for k in cutoffs))
    mass,_,hi=binomial(b,q)
    p=[x*UNIT//hi[-1] for x,_ in mass]
    lo=next(i for i,x in enumerate(p) if x)
    u=1+max(i for i,x in enumerate(p) if x)
    a=np.array(p[lo:u],dtype=np.int64)
    width=m*(len(a)-1)+1
    check(width<=8192)
    # For a fixed T=t, success on all m retained records iff every X_i<=t-k.
    # To avoid any success, every X_i>t-k. Each t is paid for once.
    full=power(a,m)
    keep=[0]*len(cutoffs)
    for i,k in enumerate(cutoffs):
        boundary=k-(m-1)*lo
        if fail:
            keep[i]=int(full[max(0,boundary+len(a)-1):].sum())
        else:
            keep[i]=int(full[:max(0,boundary)].sum())
    for s in range(1,len(a)):
        poly=power(a[:s] if fail else a[s:],m)
        for i,k in enumerate(cutoffs):
            ix=k+s-1-(m-1)*lo-(0 if fail else m*s)
            if 0<=ix<len(poly):
                keep[i]+=int(poly[ix])
    # Subprobability truncation is charged once across all retained events.
    # Rounding inside each new power expansion is charged once per diagonal.
    err=m*(UNIT-sum(p))+(m-1)*width*width
    check(err<UNIT)
    return [(F(max(0,UNIT-v-err),UNIT),F(UNIT-v,UNIT)) for v in keep]


def table(m,cutoffs):
    x=entries(m,B,Q,cutoffs,False)
    y=entries(m,B,FULL,cutoffs,True)
    return [dict(k=k,false=shown(a),miss=shown(b)) for k,a,b in zip(cutoffs,x,y,strict=True)]
