"""A four-by-four rational decoder. No network inputs or probabilities enter the solver."""
from fractions import Fraction as F
from math import lcm


def need(v,tag):
    if not v:
        raise ValueError(tag)


def invert(matrix):
    n = len(matrix)
    a = [[F(v) for v in row]+[F(j==i) for j in range(n)] for i,row in enumerate(matrix)]
    need(n>0 and all(len(row)==2*n for row in a),"matrix")
    for j in range(n):
        i = next((i for i in range(j,n) if a[i][j]),None)
        if i is None:
            return None
        a[j],a[i] = a[i],a[j]
        c = a[j][j]
        a[j] = [x/c for x in a[j]]
        for i in range(n):
            if i!=j:
                a[i] = [x-a[i][j]*y for x,y in zip(a[i],a[j],strict=True)]
    return [z[n:] for z in a]


def multiply(a,b):
    return [[sum(x*y for x,y in zip(row,col,strict=True))
             for col in zip(*b,strict=True)] for row in a]


def mask(scores):
    return sum(int(x>0)<<i for i,x in enumerate(scores))


def apply(m,v):
    return [sum(x*y for x,y in zip(row,v,strict=True)) for row in m]


class Decoder:
    def __init__(self,n,sums,d,h,q=2**24):
        need(type(n) is int and n>=0 and len(sums)==len(d)==len(h)==4 and
             all(len(a)==4 for a in [*d,*h]) and all(0<=v<=n for v in sums),"shape")
        self.n = n
        self.scale = F(64*(n+8)**2,q)
        self.dc = invert(d)
        hi = invert(h)
        self.enabled = bool(n and self.dc and hi)
        if self.enabled:
            self.b = multiply(d,hi)
            self.p = [F(v,n) for v in sums]
            self.sensitivity = [sum(map(abs,row))*self.scale for row in self.b]

    def project(self,scores):
        raw = mask(scores)
        if not self.enabled:
            return dict(direct=raw,unmix=raw,prior=raw,corrected=raw)
        shift = [e*self.scale for e in apply(self.b,scores)]
        return dict(direct=raw,unmix=mask(apply(self.dc,scores)),prior=mask(shift),
                    corrected=mask(v+p-F(1,2) for v,p in zip(shift,self.p,strict=True)))

    def certify(self,scores,nz,err_n):
        outcomes = self.project(scores)
        if not self.enabled:
            return dict(**outcomes,exact=outcomes["direct"]),[False]*4
        center = [a/self.n+p-F(1,2) for a,p in zip(apply(self.b,nz),self.p,strict=True)]
        actual = [a*self.scale+p-F(1,2) for a,p in zip(apply(self.b,scores),self.p,strict=True)]
        bounds = [u*err_n/self.n for u in self.sensitivity]
        need(all(abs(a-b)<=e for a,b,e in zip(center,actual,bounds,strict=True)),"rounding bound")
        known = [abs(a)>e for a,e in zip(center,bounds,strict=True)]
        expected = mask(center)
        need(all(not ok or not ((outcomes["corrected"]^expected)>>j&1)
                 for j,ok in enumerate(known)),"certified")
        return dict(**outcomes,exact=expected),known

    def integer(self):
        if not self.enabled:
            return None
        rows = []
        for p,b in zip(self.p,self.b,strict=True):
            coeff = [x*self.scale for x in b]+[p-F(1,2)]
            unit = lcm(*(x.denominator for x in coeff))
            w = [int(x*unit) for x in coeff]
            rows.append(w)
        return rows
