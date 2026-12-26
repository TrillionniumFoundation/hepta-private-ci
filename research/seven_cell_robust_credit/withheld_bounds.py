"""Finite evidence requirements for another change after a successful first adoption."""
from collections import Counter
from fractions import Fraction
from itertools import product
from math import comb
from pathlib import Path
import json

from withheld_supervise import expected,ONE


def fixed(x,n):
    return (x*ONE+n//2)//n


def after(r,k,positive):
    # A1 and B1 both favor read. C1 produces r. New tasks are complete pairs.
    read = 2+r+positive
    skip = k-positive
    direct = Fraction(read,3+k)<=Fraction(skip,2+k)
    gap = k*k+(1-r)*k-4-2*r-positive*(5+2*k)
    finite = fixed(read,3+k)<=fixed(skip,2+k)
    if direct!=(gap>=0) or finite!=direct:
        raise ValueError("tie arithmetic")
    return direct


def limits(r):
    totals = []
    checked = 0
    first = None
    for k in range(2046):
        successes = 0
        for h in range(1+k):
            accepted = after(r,k,h)
            checked += 1
            if accepted and k<=9:
                successes += comb(k,h)
            if accepted and first is None:
                first = k
        if k<=9:
            totals.append(successes)
    # Alternative single observations, all maximally favorable for abstain.
    cheap = []
    for w,z in product(range(10),repeat=2):
        change = fixed(2+r,3+w)<=fixed(z,2+z)
        if change!=(z*(1-r+w)>=4+2*r):
            raise ValueError("single cost")
        if change:
            cheap.append((w+z,w,z))
    cost = min(cheap)[0]
    return dict(c1=r,first=first,checked=checked,by_k=totals,unpaired=cost,
                witnesses=[list(pair[1:]) for pair in cheap if pair[0]==cost])


def grid():
    counts = Counter()
    correct = [0,0]
    for y in product(range(2),repeat=5):
        _,row = expected(y)
        step1 = int(y[0]==y[1]==1)
        step2 = int(y[:4]==(1,0,1,1))
        if row["adopted"]!=[step1,step2]:
            raise ValueError("independent first and second conditions")
        counts[str(step1)+str(step2)] += 1
        for j,round_ in enumerate(row["rounds"]):
            correct[j] += round_[-1]
    return dict(branches=counts,correct=correct,n=sum(counts.values()))


if __name__=="__main__":
    print(json.dumps(dict(grid=grid(),limits=list(map(limits,(0,1)))),sort_keys=True,indent=2))
