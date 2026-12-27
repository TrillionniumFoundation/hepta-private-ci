"""Exact infeasibility of all common mixtures. The checker uses no optimizer."""
from copy import deepcopy
from fractions import Fraction
from functools import cache
import json
from pathlib import Path
import sys

import numpy as np

from january_envelope import CONTROLS,rebuild
from mix_margin_cpu import panels,digest,HERE
from scale_audit import check


def prepare(january,hour,history):
    x,c = rebuild(january,hour)
    expected = json.loads((HERE/"january_envelope.json").read_bytes())
    check(digest(x.astype("<i8").tobytes())==expected["digest"])
    old = panels(history).astype(np.int64).T
    check(x.shape==(117649,13,2) and old.shape==(117649,20))
    check(np.abs(x).max()<=10**6 and np.abs(c).max()<=10**6)
    gap = x.sum(1)-c.sum(1).max(0)
    return x,c,np.c_[gap,old]


def table(x,c,v,entries):
    # A row is a positive combination of necessary inequalities. Every pure
    # rule violates it, hence so does every common mixture of pure rules.
    check(len(entries)>0 and v.shape==(len(x),22) and v.dtype==np.int64)
    check(np.abs(v).max()<10**9)
    costs = c[:,:,0].tolist()
    caps = x[:,:,0].max(0).tolist()
    clauses = []
    bounds = []
    for weights,terms,expected in entries:
        check(len(weights)==22 and all(type(a)==int and a>=0 for a in weights))
        check(type(expected)==int and expected<0)
        check(terms and len(terms)==len({i for i,_,_ in terms}))
        for i,b,a in terms:
            check(all(type(z)==int for z in (i,b,a)) and 0<=i<len(caps) and a>0)
            check(b<caps[i] and any(row[i]==b for row in costs))
        # All coordinates fit 10^9 in absolute value. Bound partial sums too.
        check(sum(weights)+sum(a for i,b,a in terms)<10**9)
        value = v@np.asarray(weights,dtype=np.int64)
        for i,b,a in terms:
            value += a*(x[:,i,0]-b)
        check(int(value.max())==expected)
        clauses.append(tuple((i,b) for i,b,a in terms))
        old_mass = sum(weights[2:])
        if old_mass:
            bounds.append(Fraction(-expected,old_mass))
    return costs,caps,clauses,min(bounds) if bounds else None


def cover(costs,caps,clauses):
    # Upper end is EXCLUDED for a strict win. Failure to beat b makes
    # all thresholds >= b unavailable, including ties and duplicate levels.
    counts = [0]*len(clauses)
    leaves = [0]*len(costs)

    @cache
    def visit(upper):
        for j,row in enumerate(costs):
            if sum(b<u for b,u in zip(row,upper,strict=True))<9:
                leaves[j] += 1
                return True
        for k,clause in enumerate(clauses):
            if all(upper[i]>b for i,b in clause):
                counts[k] += 1
                return all(visit(upper[:i]+(b,)+upper[i+1:]) for i,b in clause)
        return False

    check(visit(tuple(caps)))
    stats = visit.cache_info()
    check(sum(counts)+sum(leaves)==stats.misses)
    return dict(unique=stats.misses,shared=stats.hits,by_clause=counts,by_control=leaves)


def check_bad(x,c,v,proof):
    def corrupt(k):
        row = deepcopy(proof[0])
        if k==0:
            row[0][0] = -1
        if k==1:
            row[1][0][2] = 10**9
        if k==2:
            row[1][0][0] = 13
        if k==3:
            row[2] -= 1
        if k==4:
            row[1].append(row[1][0])
        if k==5:
            row[0][0] = True
        return row
    for i in range(7):
        try:
            if i==6:
                cover(c[:,:,0].tolist(),x[:,:,0].max(0).tolist(),[])
            else:
                table(x,c,v,[corrupt(i)])
        except ValueError:
            continue
        raise ValueError("invalid proof accepted")
    return 7


def prove(x,c,v,entries):
    costs,caps,rules,lower = table(x,c,v,entries)
    stats = cover(costs,caps,rules)
    check(lower and lower>0)
    return dict(controls=CONTROLS,heads=len(x),certificate_rows=len(entries),
                row_checks=len(x)*len(entries),max_score=max(r[2] for r in entries),
                history_gap_at_least=str(lower),coverage=stats,feasible=False,
                posthoc=True,negative_checks=check_bad(x,c,v,entries),
                score_digest=digest(v.astype("<i8").tobytes()))


if __name__=="__main__":
    proof = json.loads((HERE/"january_duals.json").read_bytes())
    print(json.dumps(prove(*prepare(*map(Path,sys.argv[1:])),proof),indent=2,sort_keys=True))
