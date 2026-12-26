"""All probabilities represented exactly in units 2**-1074. Debits use squared units."""
from fractions import Fraction
from math import isfinite,isqrt,nextafter

import numpy as np

from ..model import check


D = 1<<1074
UNIT = D*D
CAP = Fraction(UNIT,50)


def scaled(p):
    p = float(p)
    check(isfinite(p) and 0.<=p<=1.,"probability")
    a,b = p.as_integer_ratio()
    check(D%b==0,"binary64")
    return a*(D//b)


def loss(units):
    return float(Fraction(units)/UNIT)


def endpoints(s,q):
    return (s-q)*(s+q),(q-s)*(2*D-q-s)


def project(p,q,b):
    """Return the nearest feasible binary64 to p for an integer allowance b."""
    check(type(b) is int and b>=0,"allowance")
    a,c = scaled(p),scaled(q)
    if not b:
        return float(q)
    if max(endpoints(a,c))<=b:
        return float(p)
    if a>c:
        top = isqrt(c*c+b)
        s = top/D
        if scaled(s)>top:
            s = nextafter(s,0.)
    else:
        bottom = D-isqrt((D-c)*(D-c)+b)
        s = bottom/D
        if scaled(s)<bottom:
            s = nextafter(s,1.)
    u = scaled(s)
    check(min(a,c)<=u<=max(a,c) and max(endpoints(u,c))<=b,"inward clipping")
    check(max(endpoints(scaled(nextafter(s,float(p))),c))>b,"suboptimal clipping")
    return s


def binary(labels,n):
    check(isinstance(labels,np.ndarray) and labels.shape==(n,) and labels.dtype.kind in "biuf"
          and np.isin(labels,(0,1)).all(),"incomplete labels")


def actual(s,q,y):
    """Direct difference of two sums of squares, independent of the factored formula."""
    binary(y,len(q))
    check(len(s)==len(q)>0,"shape")
    total = 0
    for a,c,label in zip(s,q,y,strict=True):
        z = D*int(label)
        total += (scaled(a)-z)**2-(scaled(c)-z)**2
    return Fraction(total,len(q))


class Ledger:
    def __init__(self,cap=CAP):
        check(isinstance(cap,(Fraction,int)) and 0<=cap<=UNIT,"cap")
        self.cap = self.balance = Fraction(cap)
        self.reserved = 0
        self.active = None
        self.settled = Fraction()
        self.waiting = {}
        self.done = set()
        self.checks = 0
        self.audit()

    def audit(self):
        retained = sum((u for _,_,u in self.waiting.values()),Fraction())
        check(self.balance>=0 and self.reserved>=0 and
              self.balance+self.reserved+retained+self.settled==self.cap,"conservation")
        check(self.done.isdisjoint(self.waiting) and self.active not in self.done and
              self.active not in self.waiting and
              (self.active is not None or self.reserved==0),"identity")
        self.checks += 1

    def reserve(self,key):
        check(type(key) is int and key>=0 and key not in self.waiting and key not in self.done and
              self.active is None,"task key")
        self.reserved = self.balance//2
        self.balance -= self.reserved
        self.active = key
        self.audit()
        return self.reserved

    def deliver(self,key,p,q):
        check(type(key) is int and key==self.active and len(p)==len(q)>0,"task")
        s = tuple(project(a,c,self.reserved) for a,c in zip(p,q,strict=True))
        q = tuple(map(float,q))
        values = [max(endpoints(scaled(a),scaled(c))) for a,c in zip(s,q,strict=True)]
        check(min(values)>=0 and max(values)<=self.reserved,"worst case")
        u = Fraction(sum(values),len(values))
        self.waiting[key] = (s,q,u)
        self.balance += self.reserved-u
        self.reserved = 0
        self.active = None
        self.audit()
        return np.asarray(s)

    def receive(self,key,y):
        check(type(key) is int and key in self.waiting and self.active is None,"receipt")
        s,q,u = self.waiting[key]
        d = actual(s,q,y)
        check(u>=d,"negative refund")
        self.balance += u-d
        self.settled += d
        self.done.add(key)
        del self.waiting[key]
        self.audit()
        return d
