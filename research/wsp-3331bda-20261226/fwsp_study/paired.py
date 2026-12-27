"""Derived differences (hundredths) from arXiv:2611.34612v4 Table S25, task order."""
import json
from itertools import product
from math import comb
from statistics import mean, median

# Versus Sol, standard ridge, AlphaEdit, soft C_w. Differences, not original scores.
DELTA = [
    (-1608,8392,241,525), (-1009,8961,-87,323), (-1211,8789,502,469),
    (-1278,8722,-202,-197), (-558,9332,-461,-154), (8100,8100,711,-31),
    (2838,9178,975,62), (-200,8760,326,1126), (-657,9332,-164,-167),
    (375,9065,646,440), (8995,6699,303,227), (-2874,7126,4164,2237),
    (-212,6701,1706,1607), (1290,9500,4344,4333)
]
FAMILIES = ((0,5),(5,7),(7,9),(9,11),(11,14))


def stats(v):
    n = len(v)
    wins = sum(d>0 for d in v)
    assert not any(d==0 for d in v)
    p = sum(comb(n,j) for j in range(1+min(wins,n-wins)))
    count = sum(abs(sum(d*s for d,s in zip(v, signs))) >= abs(sum(v))
                for signs in product((-1,1), repeat=n))
    return dict(n=n, wins=wins, delta=sum(v)/(100*n), median=median(v)/100,
                sign_p=min(1.,2*p/(2**n)), swap_p=count/(2**n))


def summary():
    rows = {}
    for name, vals in zip(('Sol','ridge','AlphaEdit','soft'),zip(*DELTA)):
        clusters = [mean(vals[i:j])/100 for i,j in FAMILIES]
        groups = tuple(sum(vals[i:j]) for i,j in FAMILIES)
        blocks = stats(groups)
        rows[name] = dict(all=stats(vals), W4=stats(vals[:11]), W5=stats(vals[11:]),
                          block_swap_p=blocks['swap_p'],
                          family_weighted=mean(clusters), family=clusters)
    rows['Sol']['with_W2'] = stats([v[0] for v in DELTA]+[-3977])
    return rows


if __name__ == '__main__':
    print(json.dumps(summary(), sort_keys=True, separators=(',',':')))
