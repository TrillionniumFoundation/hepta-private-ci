"""Exact finite multiple-choice knapsack with real-valued scores and integer costs."""
import numpy as np


def validate(scores,costs,limit):
    if (scores.ndim!=2 or scores.shape[1]!=len(costs) or not scores.shape[0] or
        costs.dtype.kind not in "iu" or np.any(costs<0) or costs[0]!=0 or
        not isinstance(limit,(int,np.integer)) or limit<0 or
        not np.isfinite(scores[:,0]).all() or np.any(np.isnan(scores)) or np.isposinf(scores).any()):
        raise ValueError("nonempty score matrix with a legal zero-cost fallback and integer units required")


def frontier(scores,costs,limit):
    """Remove equal-cost losers and dominated prefixes for a weak budget inequality."""
    validate(scores,costs,limit)
    n,m=scores.shape
    prev=np.array([0.])
    cash=np.array([0])
    log=[]
    for row in scores:
        value=(prev[:,None]+row).ravel()
        used=(cash[:,None]+costs).ravel()
        legal=np.flatnonzero((used<=limit)&np.isfinite(value))
        order=legal[np.lexsort((-value[legal],used[legal]))]
        selected=order[value[order]>np.r_[-np.inf,np.maximum.accumulate(value[order])[:-1]]]
        log.append((selected//m,selected%m))
        cash=used[selected]
        prev=value[selected]
    j=len(prev)-1
    plan=np.zeros(n,int)
    for k in range(n-1,-1,-1):
        owners,choices=log[k]
        plan[k]=choices[j]
        j=owners[j]
    assert costs[plan].sum()==cash[-1] and j==0
    assert abs(scores[np.arange(n),plan].sum()-prev[-1])<1.e-10
    return plan,int(cash[-1]),float(prev[-1])


def exact(scores,costs,limit,strict):
    """Dense DP on the greatest-common-divisor lattice. All terminal costs retained."""
    validate(scores,costs,limit)
    step=max(1,int(np.gcd.reduce(costs)))
    if strict and limit%step:
        raise ValueError("unattainable exact cost")
    unit=costs//step
    size=min(limit//step,len(scores)*int(unit.max()))+1
    if strict and (size-1)*step!=limit:
        raise ValueError("unattainable exact cost")
    prev=np.array([0.])
    decisions=[]
    for row in scores:
        bound=min(size,len(prev)+int(unit.max()))
        best=np.full(bound,-np.inf)
        choice=np.zeros(bound,np.int32)
        best[:len(prev)]=prev+row[0]
        for j in range(1,len(costs)):
            c=unit[j]
            if c>=bound or not np.isfinite(row[j]):
                continue
            span=min(bound-c,len(prev))
            idx=slice(c,c+span)
            candidate=prev[:span]+row[j]
            better=candidate>best[idx]
            choice[idx][better]=j
            np.maximum(best[idx],candidate,out=best[idx])
        decisions.append(choice)
        prev=best
    terminal=size-1 if strict else int(prev.argmax())
    if not np.isfinite(prev[terminal]):
        raise ValueError("unattainable exact cost")
    budget=terminal
    plan=np.empty(len(scores),int)
    for i in range(len(plan)-1,-1,-1):
        plan[i]=decisions[i][budget]
        budget-=unit[plan[i]]
    assert budget==0 and costs[plan].sum()==terminal*step
    assert abs(scores[np.arange(len(plan)),plan].sum()-prev[terminal])<1.e-10
    return plan,int(terminal*step),float(prev[terminal])


def relaxation(scores,costs,limit,strict=False):
    """A dual upper bound, allowing either sign of the price under exact equality."""
    ix=np.arange(len(scores))
    def solve(price):
        sel=(scores-price*costs).argmax(1)
        used=int(costs[sel].sum())
        value=float(scores[ix,sel].sum())
        return used,value,value+price*(limit-used)
    magnitude=2.*np.max(np.abs(scores[np.isfinite(scores)]))+1.
    left=solve(-magnitude if strict else 0.)
    if left[0]<=limit:
        if strict and left[0]!=limit:
            raise ValueError("unattainable exact cost")
        return left[2]
    right=solve(magnitude)
    assert right[0]<=limit
    bound=min(left[2],right[2])
    for _ in range(36):
        if right[0]==limit:
            break
        price=(left[1]-right[1])/(left[0]-right[0])
        row=solve(price)
        bound=min(bound,row[2])
        if row[0] in (left[0],right[0],limit):
            break
        if row[0]>limit:
            left=row
        else:
            right=row
    return bound
