"""Shared exact integer scales for local products. No individual rows leave the owner."""
from dataclasses import dataclass
from math import inf,nextafter
import sys

import numpy as np

from ..direct_pcg.certificate import D,M,lift
from ..direct_shards.wire import N
from ..model import check


U = D**4


def integers(v):
    values = [float(x).as_integer_ratio() for x in v]
    scale = max((den for _,den in values),default=1)
    check(scale<=D,"binary32 denominator")
    return [n*(scale//d) for n,d in values],scale.bit_length()-1


def upward(n):
    x = n/U
    if lift(x,U)<n:
        x = nextafter(x,inf)
    check(lift(x,U)>=n,"upper")
    return x


@dataclass(frozen=True)
class Rows:
    a: tuple
    labels: tuple
    exponent: int

    def residual(self,x,subtract=True):
        coeff,exp = integers(x)
        scale = self.exponent+exp
        values = [sum(v*coeff[j] for j,v in row)-(label<<scale if subtract else 0)
                  for row,label in zip(self.a,self.labels,strict=True)]
        return values,scale

    def gradient(self,residual):
        r,e = residual
        result = [0]*N
        for z,row in zip(r,self.a,strict=True):
            for j,v in row:
                result[j] += z*v
        return [v<<(447-self.exponent-e) for v in result]

    def size(self):
        seen = set()
        def visit(item):
            if id(item) in seen:
                return 0
            seen.add(id(item))
            nested = sum(visit(k) for k in item) if isinstance(item,tuple) else 0
            return sys.getsizeof(item)+nested
        return sys.getsizeof(self)+visit(self.a)+visit(self.labels)+visit(self.exponent)


def prepare(a,y):
    check(a.shape==(len(y),N) and np.isfinite(a).all() and np.isin(y,(0,1)).all() and
          np.array_equal(a,a.astype("<f4")),"training rows")
    i,j = np.nonzero(a)
    unique,reverse = np.unique(a[i,j],return_inverse=True)
    table,exp = integers(unique)
    grouped = [[] for _ in y]
    for row,col,k in zip(i.tolist(),j.tolist(),reverse.tolist(),strict=True):
        grouped[row].append((col,table[k]))
    return Rows(tuple(tuple(v) for v in grouped),tuple(y.astype(int).tolist()),exp)


def product(first,second):
    a,m = first
    b,n = second
    return sum(x*y for x,y in zip(a,b,strict=True))<<(596-m-n)


def ridge(x,p):
    return 4*sum(lift(v,D)*lift(w,D) for v,w in zip(x,p,strict=True))*D*D


def regularizer(x):
    return [4*lift(v,D)*D*D for v in x]


def point(x,p,step):
    y = (x.astype(float)+float(step)*p.astype(float)).astype("<f4")
    check(np.isfinite(y).all(),"candidate")
    return y


def summand(v):
    return sum(a*a for a in v)


def bounds(center,radius,loss,change):
    # Divide by 4 for strong convexity. Both sums are in units of D^-6.
    grad_upper = summand([abs(c)+r for c,r in zip(center,radius,strict=True)])
    bound = min(grad_upper,4*loss*D*D)+4*change*D*D
    check(bound>=0,"gap")
    return bound,grad_upper
