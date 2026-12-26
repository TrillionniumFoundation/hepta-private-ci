"""Finite capacity bounds with no forecast requirement. The oracle is never used as routing input."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from ..policy import SIZE,WIDTH,EPOCHS


def bounds(rewards,total_directions):
    if any(type(x) is not int or x<=0 for x in rewards) or len(rewards)>total_directions:
        raise ValueError("nonpositive weight or excessive directions")
    budget = total_directions//10
    target = (19*sum(rewards)+19)//20
    ordered = sorted(rewards,reverse=True)
    achieved = sum(ordered[:budget])
    lots = Counter(ordered)
    remaining = target
    need = 0
    for x in ordered:
        if remaining<=0:
            break
        need += 1
        remaining -= x
    return dict(multiplicity={str(k):n for k,n in sorted(lots.items())},nonempty=len(ordered),
                maximum=sum(ordered),target=target,available=total_directions,budget=budget,
                oracle_with_budget=achieved,min_edges=need,feasible=achieved>=target)


def census(rows,cap):
    # Simulator only. For a distinct epoch, caller, owner the decision admits all its rows.
    weights = Counter()
    individual = defaultdict(list)
    for e,i,o in rows:
        if not (0<e<EPOCHS and 0<=i<SIZE and 0<=o<SIZE and i!=o):
            raise ValueError("schedule scope")
        weights[e,i,o] += 1
    if max(weights.values(),default=0)>WIDTH:
        raise ValueError("impossible request count")
    for (e,i,o),n in weights.items():
        individual[e,i].append(n)
    result = bounds(list(weights.values()),cap)
    result["oracle_per_batch"] = {str(k):sum(sum(sorted(g,reverse=True)[:k]) for g in individual.values())
                                  for k in (1,2,3,4,5,6,7,8)}
    return result


def ex_ante(budget):
    return str(F(WIDTH*budget,SIZE-1))
