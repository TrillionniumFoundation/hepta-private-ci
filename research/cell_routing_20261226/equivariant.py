"""Order-independent decisions under joint uncertainty in pooled count rows."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache

from allocate import candidates, feasible
from prefix import require

BUDGETS = (0, 1, 3, 10)


def same(bins, plan):
    return len(set(zip(bins,plan,strict=True))) == len(set(bins))


def lower(counts, bins, plan, h):
    """Minimum product ratio to equal allocation after at most h label-row omissions."""
    require(same(bins,plan) and plan in feasible(len(bins)) and type(h) is int and h >= 0,
            "plan")
    choices = dict(zip(bins,plan,strict=True))
    frontier = [F(1)]*(h+1)
    for name, multiplicity in Counter(bins).items():
        b = choices[name]
        if b == 1:
            continue
        a, first, second, _ = counts[name]
        if b == 0:
            def factor(k):
                r = a-min(a,k)
                return F(r+1,r+first+2)**multiplicity
        else:
            def factor(k):
                s = second-min(second,k)
                return (1+F(s+1,a+first+2))**multiplicity
        penalty = [factor(k) for k in range(h+1)]
        frontier = [min(frontier[q-j]*penalty[j] for j in range(q+1))
                    for q in range(h+1)]
    return frontier[-1]


def choose(counts, bins):
    default = (1,)*len(bins)
    plans = [b for b in feasible(len(bins)) if same(bins,b)]
    unique = candidates([counts[x] for x in bins])
    fallback = len(unique) != 1
    old = unique[0] if not fallback else default
    require(same(bins,old), "non-symmetric optimum")
    out = {"even":(default,False,F(1)), "unique":(old,fallback,lower(counts,bins,old,0))}
    for h in BUDGETS:
        scores = {b:(lower(counts,bins,b,h),-b.count(0)) for b in plans}
        peak = max(scores.values())
        tied = [b for b in plans if scores[b] == peak]
        b = tied[0] if len(tied) == 1 else default
        require(scores[b][0] >= 1 and (b == default or scores[b][0] > 1), "dominance")
        out["omit"+str(h)] = (b,len(tied)>1,scores[b][0])
    return out


@lru_cache(maxsize=4096)
def recipe(sorted_rows):
    bins = tuple(k for k,_ in sorted_rows)
    table = dict(sorted_rows)
    return {k:(dict(zip(bins,b,strict=True)),tied,ratio)
            for k,(b,tied,ratio) in choose(table,bins).items()}


def allocate(counts,bins):
    table = recipe(tuple(sorted((k,tuple(counts[k])) for k in bins)))
    return {k:(tuple(action[x] for x in bins),tied,ratio)
            for k,(action,tied,ratio) in table.items()}
