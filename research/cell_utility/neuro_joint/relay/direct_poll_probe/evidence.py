"""Exact support checks and indistinguishable-law feasibility."""
from collections import Counter
from fractions import Fraction as F
from prefix import root
from ..direct_poll_floor.simplex import maximize,dot
from ..direct_repeated.study import check


RISKS = (F(1,20),F(1,100))


def sample_bound(accepted,alpha):
    check(0<=accepted<=1 and 0<alpha<1,"probability")
    if accepted==1:
        return None
    n,p = 1,accepted
    while p>alpha:
        n += 1
        p *= accepted
    check(p<=alpha and (n==1 or accepted**(n-1)>alpha),"least sample size")
    return n


def mixture(counts):
    # Each row is the distribution from one class, in integer counts.
    # If all columns are bounded above by the corresponding reference count,
    # matching total mass forces equality in every column.
    n = len(counts)-1
    outcomes = sorted(set().union(*counts))
    matrix = [[row[x] for row in counts[1:]] for x in outcomes]
    rhs = [counts[0][x] for x in outcomes]
    x,y,steps = maximize(matrix,rhs,[1]*n)
    check(sum(x)==dot(y,rhs)<=1,"domination")
    return dict(mass=sum(x),mix=x if sum(x)==1 else None,steps=steps)


def evidence(logs,threshold):
    counts = [Counter(series) for series in logs]
    draws = len(logs[0])
    check(0<=threshold<1 and len(logs)>1 and draws and all(sum(c.values())==draws for c in counts),
          "worlds")
    shared = set(counts[0])
    reject = [F(sum(n for k,n in c.items() if k not in shared),draws) for c in counts[1:]]
    worst = 1-(1-threshold)*min(reject)
    ambiguity = mixture(counts)
    same = [i for i,c in enumerate(counts[1:],1) if c==counts[0]]
    check(not same or ambiguity["mass"]==1,"single duplicate")
    check(not min(reject) or ambiguity["mass"]==0,"outside support")
    return dict(shared=len(shared),unique=len(set().union(*counts)),miss=reject,worst=worst,
                equal=same,ambiguity=ambiguity,
                repetitions=[sample_bound(worst,alpha) for alpha in RISKS])
