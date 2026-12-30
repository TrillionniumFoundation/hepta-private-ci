"""Independent enumeration and power checks. Only synthetic IDs are used."""
from pathlib import Path
from math import comb
from fractions import Fraction as F
from itertools import combinations, product
from collections import Counter
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fifth_gate import certify_fifth, _bound, SIZES


def check(v):
    if not v:
        raise ArithmeticError('test failed')


def small():
    distributions = observations = failures = 0
    largest = F()
    for N in range(1,11):
        for n in range(N+1):
            samples = list(combinations(range(N),n))
            laws = [Counter(sum(i<t for i in s) for s in samples) for t in range(N+1)]
            for d in (2,5,20,80):
                bounds = []
                for e in range(n+1):
                    options = [t for t in range(e,N-n+e+1)
                               if d*sum(v for k,v in laws[t].items() if k<=e)>len(samples)]
                    exact = max(options)-e
                    result,_ = _bound(N,n,e,d)
                    check(result==exact)
                    bounds.append(result)
                for t,freq in enumerate(laws):
                    lost = sum(count for k,count in freq.items() if t-k>bounds[k])
                    check(d*lost<=len(samples))
                    largest = max(largest,F(d*lost,len(samples)))
                    distributions += 1
                    observations += len(samples)
                    failures += lost
    u, proof = _bound(80,79,0)
    check(u==0 and proof['numerator_at_next']=='1' and proof['denominator']=='80')
    return dict(distributions=distributions, subsets=observations,
                undercovered_outcomes=failures, maximum_budget_ratio=str(largest),
                equality_at_one_over_80_correct=True)


def joint_small():
    # Every possible error count in four cells and every global split.
    # Each count represents all permutations within its corresponding cell.
    sizes = (4,3,3,2)
    total = sum(sizes)
    splits = tuple(combinations(range(total),total//2))
    cuts = [sum(sizes[:i]) for i in range(len(sizes))]
    configs = tuple(product(*(range(k+1) for k in sizes)))
    summary = {}
    for d in (5,80):
        tables = {(k,n,e):_bound(k,n,e,d)[0] for k in set(sizes)
                  for n in range(k+1) for e in range(n+1)}
        worst = over = 0
        for errors in configs:
            bad = 0
            for split in splits:
                for start,k,t in zip(cuts,sizes,errors):
                    n = sum(start<=i<start+k for i in split)
                    x = sum(start<=i<start+t for i in split)
                    if t-x>tables[k,n,x]:
                        bad += 1
                        break
            worst = max(worst,bad)
            over += bad
        check(d*worst<=4*len(splits))
        summary[str(d)] = dict(splits=len(splits), error_configurations=len(configs),
                               any_failure_count=over,worst_any_failure=str(F(worst,len(splits))))
    return summary


def power():
    # Even a perfect proposal cannot pass if zero calibration errors fail.
    # A direct endpoint test suffices. Compute the marginal and joint support
    # probabilities under the specified global sample, not independent splits.
    den = comb(1536,768)
    allowed = []
    for n in range(192):
        u = 192-n
        k = u//20+1
        exact = 80*comb(u,k)<=comb(192,k)
        check(exact == (20*_bound(192,n,0)[0]<=u))
        if exact:
            allowed.append(n)
    intervals = []
    for k in allowed:
        if not intervals or k!=intervals[-1][1]+1:
            intervals.append([k,k])
        else:
            intervals[-1][1] = k
    one = F(sum(comb(192,n)*comb(1344,768-n) for n in allowed),den)
    both = F(sum(comb(192,a)*comb(192,b)*comb(1152,768-a-b)
                 for a in allowed for b in allowed),den)
    check(0<both<one<F(1,100))
    def upper_ppb(q):
        return -((-q*10**9)//1)
    return dict(small_cell_zero_error_calibration_intervals=intervals,
                one_small_pass_upper_ppb=upper_ppb(one),
                both_small_pass_upper_ppb=upper_ppb(both),
                either_small_pass_upper_ppb=upper_ppb(2*one-both))


def interface():
    order = [(101*i+31)%1536+1 for i in range(1536)]
    cal = list(reversed(order[::2]))
    counts = [(384,7),(192,1),(96,0),(96,0)]
    r = certify_fifth(order,cal,counts)
    check([x['R'] for x in r['cells']]==[19,8,6,6])
    check([x['accept'] for x in r['cells']]==[True,True,False,False])
    check(r['accepted_ids']==order[1:1152:2] and r['accepted_error_upper']==27)
    r2 = certify_fifth(list(map(str,order)),set(map(str,cal)),
                       [dict(n=n,e=e) for n,e in counts])
    check(r2['accepted_ids']==list(map(str,r['accepted_ids'])))
    boundary = certify_fifth(order,cal,[(384,8),(192,2),(96,0),(96,0)])
    check(not boundary['accepted_ids'] and boundary['accepted_correct_lower']==0)
    all_in_first = certify_fifth(order,order[:768],[(768,0),(0,0),(0,0),(0,0)])
    check([x['R'] for x in all_in_first['cells']]==[0,384,192,192])
    check(all_in_first['accepted_count']==0)
    invalid = [(set(order),cal,counts),(order[:-1],cal,counts),
               (order[:-1]+order[:1],cal,counts),(order,cal[:-1],counts),
               (order,cal[:-1]+cal[:1],counts),(order,cal[:-1]+[0],counts),
               (order,cal,counts[:3]),(order,cal,[(384,False)]+counts[1:]),
               (order,cal,[(384,385)]+counts[1:]),(order,cal,[(384,-1)]+counts[1:]),
               (order,cal,[(383,0),(193,1)]+counts[2:]),
               (order,cal,[dict(n=384,e=3,extra=1)]+counts[1:]),
               (order,cal[:-1]+[str(cal[-1])],counts),
               (order,cal,[(384,7.0)]+counts[1:])]
    for args in invalid:
        try:
            certify_fifth(*args)
        except ValueError:
            continue
        raise ValueError('bad inputs accepted')
    compact = [{k:v for k,v in cell.items() if k!='witness'} for cell in r['cells']]
    return dict(synthetic_balanced=compact,
                accepted_count=r['accepted_count'],bad_at_most=r['accepted_error_upper'],
                no_candidates_when_no_unlabelled_or_no_calibration=True,
                bad_cases_rejected=len(invalid))


if __name__=='__main__':
    print(json.dumps(dict(synthetic_only=True, individual=small(),
        family=joint_small(), power=power(), interface=interface()),sort_keys=True,indent=2))
