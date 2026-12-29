"""Separate post-hoc two-query experiment. Select tests without the target opcode."""
from collections import Counter
from functools import lru_cache
import math
from semantics import OPS, ORACLE, probe, require


def choose(probabilities, signatures, depth=2):
    """Optimize predicted exact restoration probability over binary decision trees."""
    require(len(probabilities)==len(signatures)==6 and
            all(math.isfinite(p) and p>=0 for p in probabilities) and abs(sum(probabilities)-1)<1e-10,
            'probabilities')
    count = len(signatures[0])
    require(1<=count<=3 and all(len(row)==count and all(type(v) is bool for v in row)
            for row in signatures), 'truth table')
    require(type(depth) is int and 0<=depth<=count,'query depth')

    # Compare candidate masses exactly, including ties from different tree shapes.
    fractions = [float(p).as_integer_ratio() for p in probabilities]
    scale = max(d for n,d in fractions)
    mass = [n*(scale//d) for n,d in fractions]

    @lru_cache(maxsize=None)
    def tree(remaining, tests, budget):
        # At a leaf selecting a single candidate recovers its probability mass.
        best, plan = max(mass[i] for i in remaining), None
        if not budget:
            return best,plan
        for j in tests:
            groups = [tuple(i for i in remaining if signatures[i][j] is value)
                      for value in (False,True)]
            if not all(groups):
                continue
            rest = tuple(t for t in tests if t!=j)
            left,right = (tree(g,rest,budget-1) for g in groups)
            value = left[0]+right[0]
            if value>best:
                best,plan = value,(j,left[1],right[1])
        return best,plan
    value,plan = tree(tuple(range(6)),tuple(range(count)),depth)
    return value/scale, plan


def ask(signatures, priority, oracle, *, plan=None, fixed=()):
    """Obtain only the requested bits and return matching candidates in the given order."""
    pool = tuple(priority)
    require(sorted(pool)==list(range(6)), 'candidate ordering')
    asked = set()
    while plan is not None or fixed:
        if fixed:
            j,fixed = fixed[0],fixed[1:]
        else:
            j = plan[0]
        require(j not in asked and len(asked)<2, 'query budget')
        answer = oracle(j)
        require(type(answer) is bool, 'behavioral oracle')
        asked.add(j)
        pool = tuple(i for i in pool if signatures[i][j] is answer)
        require(pool,'inconsistent tests')
        if plan is not None:
            plan = plan[1+int(answer)]
    return pool,len(asked)


def compare(samples, forecasts, ranges):
    # This uses a synthetic test oracle derived from the source operator.
    # No order or decision tree can read this function before it is queried.
    results = {}
    for model, probabilities in forecasts.items():
        summary = {k:Counter() for k in ('first_two_local','adaptive_two_local')}
        precise = {k:[] for k in summary}
        for (site,y,_),p in zip(samples,probabilities,strict=True):
            signatures = tuple(tuple(probe(site.schema,site.typ,op,x,z) for x,z in site.witnesses)
                               for op in OPS)
            def oracle(j):
                return ORACLE[y](*site.witnesses[j])
            ranking = sorted(range(6),key=lambda i:-p[i])
            count = min(2,len(site.witnesses))
            _,plan = choose(tuple(map(float,p)),signatures,count)
            for mode,c in summary.items():
                kwargs = dict(plan=plan) if mode=='adaptive_two_local' else dict(fixed=tuple(range(count)))
                candidates,q = ask(signatures,ranking,oracle,**kwargs)
                first = candidates[0]
                precise[mode].append(int(first==y))
                c['queries'] += q
                c['exact_first_survivor'] += int(first==y)
                c['other_local_match'] += int(first!=y and signatures[first]==signatures[y])
                c['wrong_on_local_witness'] += int(signatures[first]!=signatures[y])
                c['unique_symbol'] += int(len(candidates)==1)
                c['unanimous_local_behavior'] += int(len({signatures[i] for i in candidates})==1)
                c['rejected'] += 6-len(candidates)
                require(y in candidates, 'oracle inconsistency')
        for mode, hits in precise.items():
            per_file = [sum(hits[x:z])/(z-x) for x,z in ranges]
            summary[mode]['equal_file_exact'] = math.fsum(per_file)/len(per_file)
        a,b = precise.values()
        x = [sum(b[i:j])/(j-i)-sum(a[i:j])/(j-i) for i,j in ranges]
        summary['adaptive_minus_fixed'] = dict(
            changed_to_exact=sum(u<v for u,v in zip(a,b)),
            changed_from_exact=sum(u>v for u,v in zip(a,b)),
            file_gain_tie_loss=[sum(v>0 for v in x),sum(v==0 for v in x),sum(v<0 for v in x)],
            omit_one_file=[(math.fsum(x)-val)/(len(x)-1) for val in (max(x),min(x))])
        results[model] = summary
    return results
