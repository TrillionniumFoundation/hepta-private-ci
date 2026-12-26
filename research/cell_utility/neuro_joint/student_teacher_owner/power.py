"""Exact fixed-size tests. One heap entry per remaining count of color-only observations."""
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from heapq import heappop,heappush
from itertools import product
from math import comb,lcm

from ..student_teacher_guard import protocol as g

check = g.check
RISK = F(1,20*48)
TARGET = F(15,16)
RADII = (F(0),g.RADIUS)
HORIZONS = (32,64,96,128,256,512,1024)
POWERS = (F(1,2),F(4,5))
MODES = ("intent","reward")
CAP = 2048
SCALE = 10**12


def decimal(value):
    # Exact truncation toward zero, including for very large integers.
    integer = abs(value.numerator)*SCALE//value.denominator
    return ("-" if value<0 else "")+f"{integer//SCALE}.{integer%SCALE:012d}"


def probabilities(q,mode):
    check(0<=q<=1 and mode in MODES)
    if mode=="intent":
        return q,F(0),1-q
    return q*F(5,6),q/6+(1-q)*F(25,72),(1-q)*F(47,72)


def integers(values):
    common = lcm(*(v.denominator for v in values))
    return tuple(int(v*common) for v in values),common


def setup(mode,radius):
    check(radius in RADII)
    null = probabilities(F(47,55)+radius,mode)
    alt = probabilities(TARGET,mode)
    rank,_ = integers([v/u if u else F(0) for u,v in zip(null,alt,strict=True)])
    check(rank[0]>rank[2]>0 and (not rank[1] or rank[0]>rank[1]>rank[2]))
    return integers(null),integers(alt),rank


def sorted_cells(n,menu):
    # b exclusive blind, s shared, c exclusive color. Each c gives a decreasing list in s.
    (u,_),(v,_),w = menu
    heap = []
    b0,b1,top = u[0]**n,v[0]**n,w[0]**n
    for c in range(n+1):
        heappush(heap,(-top,n-c,0,b0,b1))
        if c<n:
            b0 = b0*(n-c)*u[2]//((c+1)*u[0])
            b1 = b1*(n-c)*v[2]//((c+1)*v[0])
            top = top//w[0]*w[2]
    while heap:
        negative,b,s,p0,p1 = heappop(heap)
        yield -negative,b,s,p0,p1
        if b and w[1]:
            x = p0*b*u[1]//((s+1)*u[0])
            y = p1*b*v[1]//((s+1)*v[0])
            heappush(heap,(negative//w[0]*w[1],b-1,s+1,x,y))


@dataclass(frozen=True)
class Test:
    cutoff:tuple
    tied:int
    weight:F
    strict_risk:F
    strict_power:F
    power:F
    # Only retain the upper tail for replay at the primary size.
    certain:tuple
    frontier:tuple

    def report(self):
        return dict(cutoff=self.cutoff,tied=self.tied,boundary_randomization=decimal(self.weight),
                    risk=decimal(self.strict_risk),strict=decimal(self.strict_power),randomized=decimal(self.power))

    @lru_cache(maxsize=3000)
    def apply(self,law):
        check(self.frontier and sum(law)==1)
        counts,den = integers(law)
        n = sum(self.cutoff)
        powers = [[q**j for j in range(n+1)] for q in counts]
        def add(part):
            return sum(coef*powers[0][b]*powers[1][s]*powers[2][n-b-s] for b,s,coef in part)
        full = den**n
        strict = F(add(self.certain),full)
        randomized = strict+self.weight*F(add(self.frontier),full)
        check(0<=strict<=randomized<=1)
        return strict,randomized


@lru_cache
def solve(n,mode,radius):
    check(0<n<=CAP)
    menu = setup(mode,radius)
    den0,den1 = menu[0][1]**n,menu[1][1]**n
    target = den0*RISK.numerator
    p0 = p1 = 0
    certain = []
    cells = sorted_cells(n,menu)
    current = next(cells)
    while current is not None:
        key,b,s,_,_ = current
        cutoff = (b,s,n-b-s)
        m0 = m1 = tied = 0
        boundary = []
        while current is not None and current[0]==key:
            _,b,s,x,y = current
            tied += 1
            m0 += x
            m1 += y
            if n<=128:
                boundary.append((b,s,comb(n,b)*comb(n-b,s)))
            current = next(cells,None)
        if (p0+m0)*RISK.denominator>=target:
            share = (RISK*den0-p0)/m0
            check(0<share<=1 and (p0+share*m0)/den0==RISK)
            power = (p1+share*m1)/den1
            check(0<=power<=1)
            return Test(cutoff,tied,share,F(p0,den0),F(p1,den1),power,tuple(certain),tuple(boundary))
        p0 += m0
        p1 += m1
        certain.extend(boundary)
    raise ArithmeticError("empty likelihood tail")


def minimum(mode,radius,target):
    # The best randomized power is nondecreasing since one can ignore the last observation.
    low,high = 0,None
    for n in (*HORIZONS,CAP):
        if solve(n,mode,radius).power>=target:
            high = n
            break
        low = n
    if high is None:
        return dict(over=CAP)
    while low+1<high:
        n = (low+high)//2
        if solve(n,mode,radius).power>=target:
            high = n
        else:
            low = n
    prev = solve(low,mode,radius).power if low else RISK
    current = solve(high,mode,radius).power
    check(prev<target<=current)
    return dict(events=high,previous=decimal(prev),at=decimal(current))


def table():
    out = {}
    for radius in RADII:
        records = out[str(radius)] = {}
        for mode in MODES:
            grid = {str(n):solve(n,mode,radius).report() for n in HORIZONS}
            thresholds = {str(x):minimum(mode,radius,x) for x in POWERS}
            records[mode] = dict(grid=grid,minimum=thresholds)
        for n in HORIZONS:
            check(solve(n,"intent",radius).power>=solve(n,"reward",radius).power)
    return out
