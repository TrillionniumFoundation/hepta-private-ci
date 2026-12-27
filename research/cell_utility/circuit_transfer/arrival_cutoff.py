"""Exact finite-probability brackets for the public four-panel activation policy."""
from fractions import Fraction as F
from math import comb,prod
from pathlib import Path
import json

from arrival_risk import bracket,cap,calculate,symmetric_loss,w

K = 6
DEN = 10**12


def panel_counts(hist,high,depth=K):
    dim = len(high)
    layers = [{(0,)*dim:1}]+[{} for _ in range(depth)]
    n = 0
    for row,count in hist:
        if not any(row):
            continue
        n += count
        # Process a whole multiplicity once; descending order keeps sources disjoint.
        for i in reversed(range(depth)):
            for d in range(1,min(count,depth-i)+1):
                out = layers[i+d]
                ways = comb(count,d)
                for key,m in layers[i].items():
                    target = tuple(v+d*x for v,x in zip(key,row))
                    out[target] = out.get(target,0)+m*ways
    ok,bad = [],[]
    for j,states in enumerate(layers):
        w.check(sum(states.values())==comb(n,j))
        ok.append(sum(c for a,c in states.items() if all(0<=x<=h for x,h in zip(a,high))))
        bad.append(comb(n,j)-ok[-1])
    return dict(n=n,success=ok,failure=bad)


def polynomial(n,coeff,p):
    return sum(v*p**k*(1-p)**(n-k) for k,v in enumerate(coeff) if v)


def window(rows,p):
    low = prod(polynomial(t["n"],t["success"],p) for t in rows)
    high = prod(1-polynomial(t["n"],t["failure"],p) for t in rows)
    w.check(F(0)<=low<=high<=F(1))
    return low,high


def cutoff(rows,limit,side,den=DEN):
    # side 0 lower bound is decreasing by event inclusion of the discarded tail
    # into failure. Side 1 upper bound discards the tail from failure.
    left,right = 0,(limit*den).__ceil__()
    w.check(all(right*t["n"]<den for t in rows))
    while right-left>1:
        m = (left+right)//2
        if window(rows,F(m,den))[side]>=F(19,20):
            left = m
        else:
            right = m
    w.check(window(rows,F(left,den))[side]>=F(19,20)>window(rows,F(right,den))[side])
    return F(left,den),F(right,den)


def solve(data):
    r = calculate(data)
    p,gain,_,high = cap(data)
    panels = [panel_counts(t["changes"],limit) for t,limit in zip(data,high)]
    for t in panels:
        w.check(0<t["n"] and t["failure"][0]==0 and t["failure"][1]>0)
    ceiling = F(r["boundary"][1])
    w.check(ceiling<=p<=F(1,2) and symmetric_loss(r["balanced_pairs"],ceiling)>F(1,20))
    left,_ = cutoff(panels,ceiling,0)
    _,right = cutoff(panels,ceiling,1)
    w.check(left<right<ceiling)
    # Probability of *no correctness changes*. Choices with identical outcomes
    # on all six languages do not affect this finite event.
    relevant = sum(t["n"] for t in panels)
    none = (1-right)**relevant
    return dict(depth=K,counts=panels,minimum_guarantee=str(left),maximum_excluded=str(right),
                expected_prompts_upper=str(right*sum(t["n"] for t in data)),
                expected_gain_upper=str(right*gain),no_change_lower_ppm=(none*10**6).__floor__(),
                new_trials=0,external_quality=False)


if __name__=="__main__":
    data = json.loads(Path(__file__).with_name("arrival_hist.json").read_bytes())
    print(json.dumps(solve(data),sort_keys=True,separators=(",",":")))
