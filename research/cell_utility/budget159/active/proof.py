"""An exact common binary denominator for comparison rows, saved parameters and multipliers."""
from fractions import Fraction as F
import numpy as np


def certify(a,b,lam,before,after,radius):
    old,new = (np.frombuffer(k,dtype="<f8") for k in (before,after))
    if (old.shape!=new.shape or a.shape!=(len(b),len(old)) or not len(b) or not len(old) or
            lam.shape!=b.shape or b.ndim!=1 or radius<=0):
        raise ValueError("incompatible witness")
    # Zeros never enter the sparse row representation. Exact conversion rejects infinities and NaNs.
    rows = [[(int(j),float(row[j]).as_integer_ratio()) for j in np.flatnonzero(row)] for row in a]
    sets = [[float(v).as_integer_ratio() for v in z] for z in (old,new,lam,b)]
    scale = max([d for group in sets for _,d in group]+[d for row in rows for _,(_,d) in row])
    x,y,w,c = [[n*(scale//d) for n,d in group] for group in sets]
    delta = [r-l for l,r in zip(x,y)]
    if min(w)<0:
        raise ValueError("dual sign")
    transpose = [0]*len(x)
    slack = []
    for row,weight,rhs in zip(rows,w,c,strict=True):
        total = -rhs*scale
        for j,(n,d) in row:
            coef = n*(scale//d)
            total += coef*delta[j]
            transpose[j] += weight*coef
        slack.append(total)
    sq = sum(t*t for t in delta)
    radius = F(radius)
    if sq*radius.denominator**2>radius.numerator**2*scale**2:
        raise ValueError("radius")
    if min(slack)<0:
        raise ValueError("order")
    gap = (sq-2*sum(l*r for l,r in zip(w,c)))*scale**2 + sum(t*t for t in transpose)
    if gap<0 or gap*10**7>2*scale**4:
        raise ValueError("objective")
    return dict(gap=str(F(gap,2*scale**4)),slack=str(F(min(slack),scale**2)),
                squared=str(F(sq,scale**2)),active=sum(v!=0 for v in w))
