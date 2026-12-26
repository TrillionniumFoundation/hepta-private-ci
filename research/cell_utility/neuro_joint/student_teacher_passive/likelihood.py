"""Ordered categorical likelihood ratios for pre-submission and post-feedback information."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import groupby
from math import comb,prod

from . import observer as obs

p,check = obs.o.power,obs.check
MODELS = (*obs.MODES,*p.MODES)
ORDER = 128


def probabilities(q,mode,residual=F(1,96)):
    if mode in p.MODES:
        return p.probabilities(q,mode)
    check(mode in obs.MODES and 0<=q<=1 and 0<=residual<=F(1,96))
    ambiguous = F(1,6) if mode==obs.TRAJECTORY else F(1,12)
    return q*(1-ambiguous),q*ambiguous+(1-q)*residual,(1-q)*(1-residual)


def menu(mode,radius):
    null = probabilities(F(47,55)+radius,mode)
    alt = probabilities(p.TARGET,mode)
    w,_ = p.integers([y/x if x else F(0) for x,y in zip(null,alt,strict=True)])
    check(w[0]>w[2]>0 and (w[1]==0 or w[0]>w[1]>w[2]))
    return p.integers(null),p.integers(alt),w


@lru_cache(maxsize=None)
def solve(n,mode,radius):
    check(1<=n<=p.CAP and mode in MODELS and radius in p.RADII)
    model = menu(mode,radius)
    d0,d1 = model[0][1]**n,model[1][1]**n
    earlier = []
    accepted = alt = 0
    for key,cluster in groupby(p.sorted_cells(n,model),key=lambda row:row[0]):
        x = y = 0
        ties = []
        for _,b,s,z0,z1 in cluster:
            x += z0
            y += z1
            ties.append((b,s))
        if (accepted+x)*p.RISK.denominator<p.RISK.numerator*d0:
            if n<=ORDER:
                earlier.extend(ties)
            accepted += x
            alt += y
            continue
        share = (p.RISK*d0-accepted)/x
        check(0<share<=1)
        def expanded(u,v):
            return u,v,comb(n,u)*comb(n-u,v)
        strict = tuple(expanded(u,v) for u,v in earlier)
        boundary = tuple(expanded(u,v) for u,v in ties) if n<=ORDER else ()
        b,s = ties[0]
        return p.Test((b,s,n-b-s),len(ties),share,F(accepted,d0),F(alt,d1),(alt+share*y)/d1,strict,boundary)
    raise ArithmeticError("empty critical region")


def decide(collector,radius):
    counts = collector.counts()
    test = solve(sum(counts),collector.mode,radius)
    weights = menu(collector.mode,radius)[2]
    def rank(row):
        return prod(v**k for v,k in zip(weights,row,strict=True))
    diff = rank(counts)-rank(test.cutoff)
    return (28 if diff>0 else 0),diff==0


def minimum(mode,radius,goal):
    low,high = 0,32
    while high<p.CAP and solve(high,mode,radius).power<goal:
        low,high = high,high*2
    check(solve(high,mode,radius).power>=goal)
    while high>low+1:
        n = (low+high)//2
        if solve(n,mode,radius).power<goal:
            low = n
        else:
            high = n
    x,y = solve(low,mode,radius).power,solve(high,mode,radius).power
    check(x<goal<=y)
    return dict(events=high,previous=p.decimal(x),at=p.decimal(y))


def audit():
    out = {}
    for radius in p.RADII:
        row = out[str(radius)] = {}
        for mode in MODELS:
            if mode in p.MODES:
                for n in (32,64,96,128,256):
                    check(solve(n,mode,radius)==p.solve(n,mode,radius))
                continue
            values = {str(n):solve(n,mode,radius).report() for n in p.HORIZONS}
            thresholds = {str(goal):minimum(mode,radius,goal) for goal in p.POWERS}
            row[mode] = dict(grid=values,minimum=thresholds)
        for n in p.HORIZONS:
            best = p.solve(n,"intent",radius).power
            before,after = (solve(n,m,radius).power for m in obs.MODES)
            check(before<=after<=best)
    return out
