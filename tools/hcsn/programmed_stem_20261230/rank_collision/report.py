"""Emit compact deterministic curves, upper bounds and finite counterexamples."""
from bisect import bisect_left
from fractions import Fraction
import json
from hashlib import sha256
import sys

from source import load,check
from solver import (Frontier,lp,class_frontier,class_at,density_greedy,
                    ratio_order,compressed,expand)


def quote(x):
    return [x.numerator,x.denominator]


def stamp(curve):
    return sha256(json.dumps(curve,separators=(',',':')).encode()).hexdigest()


def gap_report(f):
    rows = f.rows
    ordered = ratio_order(rows)
    greedy_misses = 0
    lost = first = None
    gap = Fraction(0)
    floor_misses = 0
    i = 0
    z = ordered[0]
    weight = value = 0
    for b,answer in enumerate(f.values[:-1]):
        while b>=weight+z.g*z.f:
            weight += z.g*z.f
            value += z.g*z.t
            i += 1
            z = ordered[i]
        relaxed = value+Fraction((b-weight)*z.t,z.f)
        slack = relaxed-answer
        check(0<=slack<z.t,'additive gap')
        floor_misses += int(slack>=1)
        if slack>gap:
            gap = slack
            gap_at = dict(budget=b,LP=quote(relaxed),oracle=answer,pivot=z.digit)
        got,selected = density_greedy(ordered,b)
        check(got<=answer,'unattainable greedy')
        if got<answer:
            greedy_misses += 1
            if first is None or answer-got>lost['gap']:
                lost = dict(budget=b,gap=answer-got,greedy=got,greedy_digit_counts=selected,
                            optimum=f.witness(b))
                if first is None:
                    first = lost
    return dict(integer_budgets=f.limit+1,floor_LP_too_large=floor_misses,
                largest_LP_gap=quote(gap),largest_gap_at=gap_at if gap else None,
                density_greedy_misses=greedy_misses,first_failure=first,worst_loss=lost)


def point(f,r,c,b):
    exact = f.witness(b)
    protected = r.witness(b)
    upper,price = lp(f.rows,b)
    digit = class_at(c,b)
    check(digit<=protected['gain']<=exact['gain']<=upper,'sandwich')
    return dict(budget=b,LP=quote(upper),price=quote(price),oracle=exact,
                worst_permutation=protected,whole_class=digit)


def panel(rows):
    f,r,c = Frontier(rows),Frontier(rows,True),class_frontier(rows)
    raw_errors = sum(z.errors for z in rows)
    for b in range(raw_errors+1):
        check(class_at(c,b)<=r.at(b)<=f.at(b),'ordering')
    knots = [[0,0]]
    for z in ratio_order(rows):
        b,u = knots[-1]
        knots.append([b+z.g*z.f,u+z.correct])
    fees = [z.fee+z.f for z in rows if z.g]
    sections = compressed(f)
    check(expand(sections)==f.values,'decode')
    inverse = []
    for pct in (1,10,25,50,75,90,95,99,100):
        count = (pct*f.total+99)//100
        inverse.append([pct,count,f.threshold(count),r.threshold(count),
                        next(cost for cost,v in c if v>=count)])
    return dict(truth_pairs_by_digit=[z.g for z in rows],all_correct=f.total,
                full_candidate_errors=raw_errors,unavoidable_at_full=f.limit,
                first_positive=[f.threshold(1),min(fees),c[1][0]],
                oracle_curve_sha256=stamp(f.values),robust_curve_sha256=stamp(r.values),
                robust_limit=r.limit,digit_breakpoints=c,
                LP_order=[z.digit for z in ratio_order(rows)],LP_knots=knots,
                inverse=inverse,oracle_deltas=sections,counterexamples=gap_report(f),
                examples=[point(f,r,c,b) for b in (0,1,100,1000,5000,10000,20000,f.limit)])


def main():
    data = load()
    if len(sys.argv)==3:
        rows = data[sys.argv[1]]
        result = point(Frontier(rows),Frontier(rows,True),class_frontier(rows),int(sys.argv[2]))
    else:
        check(len(sys.argv)==1,'use report.py [panel budget]')
        result = dict(schema='hepta.rank-collision.v1',authority='DENY_ALL',executed=False,
                      external_actions=0,fit='ex-post-counts-only',
                      budget='gross additional bad triples',
                      inverse_columns=['percent','minimum_count','oracle','worst_permutation','class'],
                      panels={k:panel(rows) for k,rows in data.items()})
    # Store integer vectors on one line so each budget remains easy to inspect.
    if 'panels' in result:
        print('{')
        meta = [(k,v) for k,v in sorted(result.items()) if k!='panels']
        for key,value in meta:
            print(' '+json.dumps(key)+': '+json.dumps(value)+',')
        print(' "panels": {')
        for pos,(name,data) in enumerate(result['panels'].items()):
            print('  '+json.dumps(name)+': {')
            keys = sorted(data)
            for i,key in enumerate(keys):
                print('   '+json.dumps(key)+': '+json.dumps(data[key],sort_keys=True)
                      +(',' if i<len(keys)-1 else ''))
            print('  }'+(',' if pos+1<len(result['panels']) else ''))
        print(' }\n}')
    else:
        print(json.dumps(result,sort_keys=True,indent=1))


if __name__=='__main__':
    main()
