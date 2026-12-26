"""Exact moments of task-balanced samples. Each exposure is (available, continued)."""
from dataclasses import dataclass
from fractions import Fraction as F
from statistics import mean


@dataclass(frozen=True)
class Law:
    p: F
    variance: F

    def risk(self, label):
        return self.variance+(self.p-label)**2


@dataclass(frozen=True)
class Pair:
    narrow: Law
    wide: Law
    coefficient: F
    gain: F


def check(table, k):
    if not (2 <= k <= len(table) and k % 2 == 0 and all(m >= 2 and 0 <= s <= m for m,s in table)):
        raise ValueError("row supply or task budget")


def parts(table):
    rates = [F(s,m) for m,s in table]
    mu = mean(rates)
    v = sum((u-mu)**2 for u in rates)/(len(rates)-1)
    w = mean(u*(1-u) for u in rates)
    correction = mean(u*(1-u)/(m-1) for u,(m,_) in zip(rates,table,strict=True))
    return rates, mu, v, w, correction


def same_law(table, k, b):
    check(table,k)
    if b <= 0 or k % b or min(m for m,_ in table) < b:
        raise ValueError("rows per selected task")
    _,mu,v,w,u = parts(table)
    n = k//b
    variance = b*b*n*(1-F(n,len(table)))*v + k*(w-(b-1)*u)
    return Law((1+k*mu)/(k+2),variance/(k+2)**2)


def compare(narrow, wide, coef, k):
    gain = k*coef/(k+2)**2
    if narrow.p != wide.p or narrow.variance-wide.variance != gain or min(narrow.variance,wide.variance)<0:
        raise ValueError("identity")
    return Pair(narrow,wide,coef,gain)


def own(table,k):
    _,_,v,_,u = parts(table)
    return compare(same_law(table,k,2),same_law(table,k,1),v-u,k)


def crossed(left,right,k):
    check(left,k)
    check(right,k)
    a,p,v,s,_ = parts(left)
    b,q,w,t,_ = parts(right)
    h = len(a)
    n = k//2
    cov = sum((x-p)*(y-q) for x,y in zip(a,b,strict=True))/(h-1)
    one_port_terms = n*((1-F(n,h))*(v+w)+s+t)
    common = (1+n*(p+q))/(k+2)
    narrow = Law(common,(one_port_terms+2*n*(1-F(n,h))*cov)/(k+2)**2)
    wide = Law(common,(one_port_terms-2*F(n*n,h)*cov)/(k+2)**2)
    return compare(narrow,wide,cov,k)


def calculations(a,b,k):
    return dict(even=own(a,k),odd=own(b,k),cross=crossed(a,b,k))
