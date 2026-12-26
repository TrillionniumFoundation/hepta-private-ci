"""Exact directional trade-offs. Each pair is (old law gain, new law gain) for one flip."""
from fractions import Fraction as F
from ..solver import check


def value(gains,policy):
    check(len(gains)==len(policy) and all(0<=p<=1 for p in policy))
    return tuple(sum((q*g[j] for g,q in zip(gains,policy,strict=True)),F(0)) for j in (0,1))


def retained(gains):
    check(all(type(v) in (int,F) for pair in gains for v in pair))
    # Start at maximum retention. Any displacement must pay from this budget.
    anchor = [int(a>0 or (a==0 and b>0)) for a,b in gains]
    remaining = value(gains,anchor)[0]
    candidates = []
    for i,(a,b) in enumerate(gains):
        if a*b<0:
            candidates.append((F(abs(b),abs(a)),i))
    dual = F(0)
    fractional = anchor.copy()
    rounded = anchor.copy()
    for ratio,i in sorted(candidates,reverse=True):
        cost = abs(gains[i][0])
        amount = min(remaining/cost,F(1))
        fractional[i] = abs(anchor[i]-amount)
        remaining -= amount*cost
        if amount<1:
            dual = ratio
            break
        rounded[i] = fractional[i]
    old,new = value(gains,fractional)
    check(old==remaining>=0 and old*dual==0 and new>=0)
    check(new==sum(max(F(0),b+dual*a) for a,b in gains),"dual gap")
    saved,lower = value(gains,rounded)
    # Falling back to the original policy always offers zero in both laws.
    if lower<0:
        rounded = [0]*len(gains)
        saved,lower = value(gains,rounded)
    check(saved>=0 and 0<=lower<=new)
    return fractional,rounded,dual


def pointwise(gains):
    return [int(a>=0 and b>=0 and (a>0 or b>0)) for a,b in gains]


def increments(table,baseline):
    return {j:2*m*(2*p-1)*(1 if baseline[j]==4 else -1) for j,(m,c,p) in table.items()}


def couple(world,base,old,new):
    # Align states, never assume identical supports. A zero-mass state is free in that law.
    keys = sorted(old.keys()|new.keys())
    check(all(base[j] in (4,5) for j in keys))
    a,b = increments(old,base),increments(new,base)
    return {(world,j):(a.get(j,F(0)),b.get(j,F(0))) for j in keys}


def decisions(gains):
    args = list(gains.values())
    optimal,rounded,price = retained(args)
    safe = pointwise(args)
    return dict(point= dict(zip(gains,safe,strict=True)),
                upper=dict(zip(gains,optimal,strict=True)),
                rounded=dict(zip(gains,rounded,strict=True))), price
