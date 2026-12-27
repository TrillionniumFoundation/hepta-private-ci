"""Local, prefix-safe blending in exact rational arithmetic."""
from fractions import Fraction as F
from math import isqrt,lcm
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS


GRID = 256
SCALE = 10**9
AMOUNTS = tuple(map(F,("0","1/10000","1/1000","1/100","1/10")))
ARM = tuple(f"{name}/{i}" for name in ("exact","floor") for i in range(len(AMOUNTS)))
CONTROLS = ("local","half","all")
MODES = CONTROLS+ARM


def geometry(p,q):
    check(sum(p)==sum(q)==1 and min(p+q)>=0 and len(p)==len(q)==3,"distributions")
    d = [b-a for a,b in zip(p,q,strict=True)]
    c = sum(v*v for v in d)
    center = sum(a*v for a,v in zip(p,d,strict=True))
    g = [v-center for v in d]
    den = lcm(c.denominator,*(v.denominator for v in g))
    coeff = int(c*den)
    lines = tuple(int(-2*v*GRID*den) for v in g)
    check(max(lines)>=0 and coeff>=0,"shape")
    return coeff,lines,den*GRID**2


def choose(row,budget):
    a,lines,den = row
    b = max(lines)
    check(budget>=0,"budget")
    cap = (den*budget.numerator)//budget.denominator
    if a==0 or GRID*(a*GRID+b)<=cap:
        k = GRID
    else:
        k = (isqrt(b*b+4*a*cap)-b)//(2*a)
    check(0<=k<=GRID and k*(a*k+b)<=cap,"allowance")
    check(k==GRID or (k+1)*(a*(k+1)+b)>cap,"maximal")
    return k


def savings(row,k,label):
    a,lines,den = row
    return F(-k*(a*k+lines[LABELS.index(label)]),den)


class Account:
    def __init__(self):
        self.exact = list(AMOUNTS)
        self.floor = [int(x*SCALE) for x in AMOUNTS]
        self.pending = None

    def forecast(self,row):
        check(self.pending is None,"unsettled outcome")
        idx = tuple(choose(row,b) for b in self.exact)
        lattice = tuple(choose(row,F(z,SCALE)) for z in self.floor)
        self.pending = row,idx,lattice
        return (0,GRID//2,GRID)+idx+lattice

    def confirm(self,label):
        check(self.pending is not None and label in LABELS,"outcome")
        row,idx,lattice = self.pending
        for i,k in enumerate(idx):
            self.exact[i] += savings(row,k,label)
        for i,k in enumerate(lattice):
            v = savings(row,k,label)
            self.floor[i] += (v.numerator*SCALE)//v.denominator
        check(min(self.exact)>=0 and min(self.floor)>=0,"ledger")
        self.pending = None