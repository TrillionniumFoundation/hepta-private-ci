"""Separate sensitivity analysis, never a dispatch policy.
A fresh 1/20 family budget for the four fixed cumulative prefixes. The original
cell-wise protocol is not changed and the confidence budgets cannot be pooled.
This diagnostic neither consumes nor emits individual sample IDs.
"""
from itertools import combinations,product
from fractions import Fraction as F
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fifth_gate import SIZES, DRAW, _bound


def check(condition):
    if not condition:
        raise ValueError('invalid prefix input or verification failure')


def prefix_diagnostic(counts):
    """Input: the same four aggregate (n,e) pairs as in the separate cell
    experiment. A row describes only the whole unlabelled part of its prefix."""
    check(isinstance(counts,(tuple,list)) and len(counts)==4)
    N = n = e = 0
    reports = []
    for size,c in zip(SIZES,counts):
        if type(c) is dict:
            check(set(c)=={'n','e'})
            c = c['n'],c['e']
        check(type(c) in (tuple,list) and len(c)==2)
        x,y = c
        check(type(x) is int and type(y) is int and 0 <= y <= x <= size)
        N += size
        n += x
        e += y
        r,_ = _bound(N,n,e)
        reports.append(dict(prefix_size=N,n=n,e=e,u=N-n,R=r,
                            average_below_or_equal_5pct=N>n and 20*r<=N-n))
    check(n == DRAW)
    return dict(diagnostic_only=True, separate_family_alpha='1/20',
                per_prefix_alpha='1/80', cumulative=reports)


def boundary(n):
    lo,hi = 0,n
    while lo+1 < hi:
        k = (lo+hi)//2
        if 20*_bound(2*n,n,k)[0]<=n:
            lo = k
        else:
            hi = k
    a = _bound(2*n,n,lo)[0]
    b = _bound(2*n,n,hi)[0]
    check(20*a <= n < 20*b)
    return dict(N=2*n,n=n,u=n,max_e=lo,at_max=a,after_max=b)


def exhaustive():
    sizes = (4,3,3,2)
    ends = (4,7,10,12)
    masks = [sum(1<<i for i in s) for s in combinations(range(12),6)]
    pre = [(1<<k)-1 for k in ends]
    design = [[(m & p,(m & p).bit_count()) for p in pre] for m in masks]
    result = {}
    for d in (5,80):
        tab = {(k,n,e):_bound(k,n,e,d)[0] for k in ends
               for n in range(k+1) for e in range(n+1)}
        worst, count = 0, 0
        for cells in product(*(range(z+1) for z in sizes)):
            # Counting every configuration up to exchange of IDs within a cell
            errors = sum(((1<<t)-1)<<(k-size) for k,t,size in zip(ends,cells,sizes))
            true = [(p & errors).bit_count() for p in pre]
            fail = 0
            for row in design:
                for k,t,(m,n) in zip(ends,true,row):
                    e = (m & errors).bit_count()
                    if t-e > tab[k,n,e]:
                        fail += 1
                        break
            worst = max(worst,fail)
            count += 1
        check(worst*d <= 4*len(design))
        result[str(d)] = dict(masks=len(design), patterns=count,
                              worst_family_failure=str(F(worst,len(design))))
    return result


def main():
    power = [boundary(n) for n in (384,576,672,768)]
    a = prefix_diagnostic([(384,0),(192,0),(96,0),(96,21)])
    b = prefix_diagnostic([(384,8),(192,0),(96,0),(96,0)])
    check(a['cumulative'][-1]['R']==38)
    check([x['average_below_or_equal_5pct'] for x in b['cumulative']]==[False,True,True,True])
    print(json.dumps(dict(synthetic_only=True, separate_family_budget=True,
             balanced=power, concentrated=a, not_nested=b, exhaustive=exhaustive()),
             sort_keys=True,indent=2))


if __name__=='__main__':
    main()
