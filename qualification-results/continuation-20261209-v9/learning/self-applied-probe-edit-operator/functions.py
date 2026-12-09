"""Actual, bounded standard-library programs underlying the publicly named software contracts."""
import collections
import itertools
import math
import operator
import statistics

def run(family, impl, values):
    xs=list(values)
    try:
        if family=='statistics':
            fn=[statistics.mean,statistics.median,statistics.median_low,statistics.median_high,
                statistics.mode,statistics.pstdev][impl]
            result=fn(xs)
        elif family=='counting':
            predicates=[lambda: len(xs),lambda: len(set(xs)),lambda: sum(bool(x) for x in xs),
                        lambda: sum(x>0 for x in xs),lambda: sum(x%2==0 for x in xs),lambda: xs.count(0)]
            result=predicates[impl]()
        elif family=='ordering':
            functions=[sorted,lambda x:sorted(x,reverse=True),lambda x:list(dict.fromkeys(x)),
                       lambda x:list(reversed(x)),lambda x:x[1:]+x[:1],lambda x:x[:]]
            result=functions[impl](xs)
        elif family=='reductions':
            functions=[lambda x:math.gcd(*x),lambda x:math.lcm(*x),math.prod,sum,
                       lambda x:max(x)-min(x),lambda x:sum(abs(v) for v in x)]
            result=functions[impl](xs)
        elif family=='accumulations':
            op=[operator.add,operator.mul,min,max,operator.sub,operator.xor][impl]
            result=list(itertools.accumulate(xs,op))
        elif family=='slicing':
            spec=[slice(1,None),slice(None,-1),slice(None,None,2),slice(1,None,2),slice(None,None,-1),slice(None)][impl]
            result=xs[spec]
        else: raise KeyError(family)
        if isinstance(result,float) and result.is_integer():result=int(result)
        return ['value',result]
    except (ValueError,statistics.StatisticsError) as exc:
        return ['exception',type(exc).__name__]
