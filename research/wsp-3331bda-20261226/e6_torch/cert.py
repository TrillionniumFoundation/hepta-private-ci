"""Exact strong-convexity certificate for reloaded FP64 parameters."""
from fractions import Fraction as F
from math import nextafter,inf
import numpy as np

def outward(x,up):
    mid=float(x)
    if (up and F(mid)<x) or (not up and F(mid)>x):
        mid=nextafter(mid,inf if up else -inf)
    if up and F(mid)<x or not up and F(mid)>x:
        raise ArithmeticError('display')
    return mid

def dyad(a):
    ratios=[float(v).as_integer_ratio() for v in a.flat]
    den=max(d for _,d in ratios)
    return np.asarray([v*(den//d) for v,d in ratios],dtype=object).reshape(a.shape),den

def bounds(x,c,weights):
    if x.shape!=c.shape or weights.ndim!=3 or weights.shape[2]!=x.shape[1]:
        raise ValueError('shape')
    n,d=x.shape
    z,a=dyad(np.vstack((x,c)))
    p,q=z[:n],z[n:]
    w,b=dyad(weights)
    ridge=sorted((p*p).sum(axis=1))[(n-1)//2]
    if not ridge>0:
        raise ValueError('degenerate ridge')
    h=p.T@p+2*(q.T@q)
    for i in range(d):
        h[i,i]+=ridge
    ref=(p.T@(q-p))@w[0].T
    hi=sum(h[i,i] for i in range(d))
    out=[]
    for r in w:
        g=h@(r-w[0]).T-ref
        square=int((g*g).sum())
        magnitude=2*n*(a*b)**2
        lo=F(square,magnitude*hi)
        up=F(square,magnitude*ridge)
        distance2=F(square,(b*ridge)**2)
        out.append([outward(lo,False),outward(up,True),outward(distance2,True)])
    return out
