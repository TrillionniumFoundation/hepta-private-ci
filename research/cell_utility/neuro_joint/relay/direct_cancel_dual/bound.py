"""Rational feasibility and adversarial Bayes comparisons."""
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS,loss

UNIT = tuple(tuple(F(int(i==j)) for i in range(3)) for j in range(3))


def extremes(m):
    check(m>=1,"leg count")
    return ((0,m,0),(0,m-1,1),(0,0,m),(1,m-1,0),(1,0,m-1))


def truth(base,row):
    return 0 if row[0] else 2 if base or row[2] else 1


def probability(v):
    return all(isinstance(t,F) and t>=0 for t in v) and sum(v)==1


def guarantees(prior,base,m,policy,rows):
    check(len(policy)==3 and all(probability(v) for v in policy),"policy")
    u = [loss(prior,y) for y in LABELS]
    risk = [[loss(p,y) for p in policy] for y in LABELS]
    def gain(row):
        y = truth(base,row)
        return u[y]-sum(c*v for c,v in zip(row,risk[y],strict=True))/m
    return tuple(gain(row) for row in rows)


def classes(base,m,weights):
    """Matrix of joint masses of observable signal and final answer."""
    check(len(weights)==5 and probability(weights),"world mixture")
    masses = [[F(0)]*3 for _ in range(3)]
    for row,weight in zip(extremes(m),weights,strict=True):
        y = truth(base,row)
        for i,c in enumerate(row):
            masses[i][y] += weight*c/m
    return masses


def upper(prior,base,m,weights):
    cells = classes(base,m,weights)
    out = F(0)
    for v in cells:
        mass = sum(v)
        if mass:
            gross = sum(t*loss(prior,y) for t,y in zip(v,LABELS,strict=True))
            out += gross-mass+sum(t*t for t in v)/mass
    return out


def verify(prior,base,m,policy,weights):
    check(probability(prior),"forecast")
    lower = min(guarantees(prior,base,m,policy,extremes(m)))
    expanded = ((a,b,m-a-b) for a in range(m+1) for b in range(m+1-a))
    check(lower==min(guarantees(prior,base,m,policy,expanded)),"extreme reduction")
    high = upper(prior,base,m,weights)
    # Independent signal-wise Bayes rule. Undefined observations have zero total weight.
    posteriors = tuple(tuple(t/sum(v) for t in v) if sum(v) else tuple(prior) for v in classes(base,m,weights))
    best = guarantees(prior,base,m,posteriors,extremes(m))
    check(high==sum(w*b for w,b in zip(weights,best,strict=True)),"Bayes bound")
    check(lower<=high,"duality")
    return lower,high
