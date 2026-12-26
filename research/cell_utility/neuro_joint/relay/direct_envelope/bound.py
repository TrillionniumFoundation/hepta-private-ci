"""Conservative loss changes in units V = D**6 under a fixed row-norm contract."""
from math import isqrt,ulp

import numpy as np

from ..direct_line.dyadic import U,summand
from ..direct_pcg.certificate import D,M,lift
from ..model import check


V = M*M


def ceiling(n):
    check(isinstance(n,int) and n>=0,"square root")
    k = isqrt(n)
    return k+int(k*k<n)


def contract(rows):
    check(1<=len(rows.a)<=512,"count")
    limit = 67<<(2*rows.exponent)
    check(all(sum(x*x for _,x in row)<=limit for row in rows.a),"row norm")


def interval(f):
    c = lift(f,U)
    if not c:
        return 0,0
    n,d = ulp(float(f)).as_integer_ratio()
    return c,(n*U+d-1)//d


def decoded(a,b,c):
    check(np.isfinite([a,b,c]).all() and b>=0 and c>=0,"statistics")
    center,radius = interval(a)
    curvature,err = interval(b)
    return center,radius,curvature+err,lift(c,U)


def error(x,direction,step,candidate):
    alpha = lift(step,D)
    values = [(lift(y,D)-lift(v,D))*D-alpha*lift(p,D)
              for y,v,p in zip(candidate,x,direction,strict=True)]
    return alpha,summand(values)


def bound(stats,n,alpha,norm2):
    s,r,t,loss = stats
    check(1<=n<=512 and min(r,t,loss,norm2)>=0,"terms")
    shifted = s+r if alpha>=0 else s-r
    line = 2*alpha*D*shifted+alpha*alpha*t
    size = D*ceiling(67*n*norm2)
    initial = D*ceiling(loss)+abs(alpha)*ceiling(t)
    correction = 2*size*initial+size*size
    return line+correction,correction
