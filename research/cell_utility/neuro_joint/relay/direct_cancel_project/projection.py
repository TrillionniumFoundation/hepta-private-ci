"""Exact active-set tests, then a conservative rational realization."""
from fractions import Fraction as F
from math import isqrt
from ..direct_repeated.study import check
from ..direct_cancel_allowance.limit import geometry,choose,SCALE,AMOUNTS
from ..direct_cancel_online.blend import combine
from ..direct_cancel_cells.model import loss,LABELS


K = 1<<80
ARMS = ("coarse","fine","project")
CATEGORIES = ("same","zero","accepted","single","pair")
V = tuple(tuple(F(i==j) for j in range(3)) for i in range(3))


def d2(p,q):
    return sum((a-b)**2 for a,b in zip(p,q,strict=True))


def risk(p,r):
    u = [b-a for a,b in zip(p,r,strict=True)]
    return sum(x*(x+2*a) for x,a in zip(u,p,strict=True))-2*min(u)


def grid_root(x):
    return F(isqrt((K*K*x.numerator)//x.denominator),K)


def fine(row,b):
    a,lines,den = row
    # The earlier coefficients are scaled to weights k/256.
    mul = K//256
    cap = (den*mul*mul*b.numerator)//b.denominator
    linear = max(lines)*mul
    if a==0 or K*(a*K+linear)<=cap:
        return F(1)
    k = (isqrt(linear**2+4*a*cap)-linear)//(2*a)
    check(k*(a*k+linear)<=cap<(k+1)*(a*(k+1)+linear),"fine cap")
    return F(k,K)


def point(p,q,b):
    if p==q:
        return "same",p,False
    if not b:
        return "zero",p,False
    if risk(p,q)<=b:
        return "accepted",q,False
    for i,e in enumerate(V):
        radius = d2(p,e)+b
        span = d2(q,e)
        if radius>=span:
            continue
        R = radius/span
        if not all(R*(1+q[j]-q[i])**2>=(1+p[j]-p[i])**2 for j in range(3) if i!=j):
            continue
        r = combine(e,q,grid_root(R))
        w = risk(p,r)
        return "single",combine(p,r,b/w) if w>b else r,w>b
    for h in range(3):
        if q[h]<=p[h]:
            continue
        bounds = [(q[h]-p[h])/2]
        for i in range(3):
            if i!=h:
                bounds.extend((p[i],(q[h]*p[i]-q[i]*p[h])/(q[h]+2*q[i])))
        t = min(bounds)
        if t<0 or 6*t*(t+p[h])<b:
            continue
        s = (grid_root(p[h]**2+2*b/3)-p[h])/2
        # Floor the scalar s itself, including at a tiny positive budget.
        # Test one additional grid step to repair the intermediate root floor.
        k = max(0,(s.numerator*K)//s.denominator)
        if 6*F(k+1,K)*(F(k+1,K)+p[h])<=b:
            k += 1
        s = F(k,K)
        check(6*s*(s+p[h])<=b<6*(s+F(1,K))*(s+p[h]+F(1,K)),"pair floor")
        return "pair",tuple(x+(2 if i==h else -1)*s for i,x in enumerate(p)),False
    raise ValueError("no active constraints")


def predict(p,q,units,arm,row):
    b = F(units,SCALE)
    if arm=="coarse":
        r = combine(p,q,F(choose(row,b),256))
    elif arm=="fine":
        r = combine(p,q,fine(row,b))
    else:
        check(arm=="project","rule")
        active,r,corrected = point(p,q,b)
        check(sum(r)==1 and min(r)>=0 and risk(p,r)<=b,"protected projection")
        other = combine(p,q,fine(row,b))
        improvement = d2(q,other)-d2(q,r)
        fallback = improvement<0
        if fallback:
            r = other
        return r,(active,corrected,fallback,max(improvement,F(0)))
    check(sum(r)==1 and min(r)>=0 and risk(p,r)<=b,"segment")
    return r,None


class Book:
    def __init__(self):
        self.units = {(m,i):int(b*SCALE) for m in ARMS for i,b in enumerate(AMOUNTS)}
        self.pending = None

    def forecast(self,p,q,cache=None):
        check(self.pending is None,"unresolved")
        row = geometry(p,q)
        estimates = {}
        if cache is None:
            cache = {}
        for (m,i),n in self.units.items():
            key = p,q,m,n
            if key not in cache:
                cache[key] = predict(p,q,n,m,row)
            estimates[m,i] = cache[key]
        self.pending = p,estimates
        return estimates

    def confirm(self,y):
        check(self.pending is not None and y in LABELS,"unpaid")
        p,estimates = self.pending
        b = loss(p,y)
        by_output = {}
        for key,(r,_) in estimates.items():
            if r not in by_output:
                by_output[r] = b-loss(r,y)
            gain = by_output[r]
            self.units[key] += (SCALE*gain.numerator)//gain.denominator
            check(self.units[key]>=0,"credit")
        self.pending = None