"""Exact, cardinality constrained training coverage. No held choices depend on this audit."""
from collections import Counter
from fractions import Fraction as F
from math import lcm

from ...reproduce import require
from ..select import value


def optimum(rows,k):
    n = len(rows[0])
    require(0<k<=n and all(len(r)==n and min(r)>=0 for r in rows),"domain")
    keep = [r for r in rows if max(r)>0]
    scale = lcm(*(q.denominator for row in keep for q in row))
    cols = [tuple(q.numerator*(scale//q.denominator) for q in col) for col in zip(*keep)] if keep else [()]*n
    score = -1
    answer = ()
    counts = Counter()

    def visit(ids,candidates,current):
        nonlocal score,answer
        total = sum(current)
        counts["visited"] += 1
        if total>score:
            score,answer = total,ids
        slots = k-len(ids)
        if not slots:
            counts["full"] += 1
            return
        gains = {j:tuple(max(0,x-y) for x,y in zip(cols[j],current,strict=True)) for j in candidates}
        sums = {j:sum(v) for j,v in gains.items()}
        order = sorted((j for j in candidates if sums[j]>0),key=lambda j:(-sums[j],j))
        if not order:
            counts["flat"] += 1
            return
        if total+sum(sums[j] for j in order[:slots])<=score:
            counts["marginal"] += 1
            return
        if total+sum(max(row) for row in zip(*(gains[j] for j in order)))<=score:
            counts["union"] += 1
            return
        front = []
        for j in order:
            if any(all(x>=y for x,y in zip(gains[i],gains[j],strict=True)) for i in front):
                counts["dominated"] += 1
            else:
                front.append(j)
        choice = front[0]
        after = tuple(max(x,y) for x,y in zip(current,cols[choice],strict=True))
        visit((*ids,choice),front[1:],after)
        visit(ids,front[1:],current)

    visit((),list(range(n)),(0,)*len(keep))
    padded = list(answer)+[i for i in range(n) if i not in answer][:k-len(answer)]
    require(len(padded)==k and value(rows,padded)==F(score,scale),"witness")
    return padded,F(score,scale),dict(counts=counts,denominator_bits=scale.bit_length(),positive=len(keep))
