"""Finite signed gain by fee. Loss CDF comparisons at all real thresholds."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def endpoint_change(gains):
    """Return signed child minus parent mass for losses. Gains are UNconditional."""
    change = Counter()
    for fee,g in gains.items():
        check(type(fee) in (F,int) and type(g) in (F,int) and fee>=0,"exact fee or gain")
        change[fee-1] += F(g)/2
        change[fee+1] -= F(g)/2
    return change


def ordered(gains):
    change = endpoint_change(gains)
    running = 0
    for t in sorted(change):
        running += change[t]
        if running<0:
            return False
    check(running==0,"total mass")
    return True


def upper_tail(p,alpha):
    check(0<alpha<=1 and min(p.values())>=0 and sum(p.values())==1,"probability")
    remaining = F(alpha)
    value = 0
    for loss in sorted(p,reverse=True):
        take = min(p[loss],remaining)
        value += take*loss
        remaining -= take
    check(remaining==0,"tail mass")
    return value/alpha


def exercise():
    # Each affected path atom gets mass 1/40. Direction 1 converts a
    # failure to success, -1 the reverse. The rest is common loss zero.
    records = ordered_count = positive_fails = cvar_comparisons = 0
    for fees in [(0,F(1,4),F(3,4)),(0,1,2),(0,F(1,2),2,F(5,2)),(0,2,4)]:
        for directions in product((-1,0,1),repeat=len(fees)):
            gains = {f:F(d,20) for f,d in zip(fees,directions)}
            parent,child = [Counter({0:1-F(len(fees),40)}) for _ in range(2)]
            for f,d in zip(fees,directions):
                parent[f+(1 if d>=0 else -1)] += F(1,40)
                child[f+(1 if d<=0 else -1)] += F(1,40)
            change = endpoint_change(gains)
            cuts = sorted(parent.keys()|child.keys()|change.keys())
            evidence = True
            for t in cuts:
                check(child[t]-parent[t]==change[t],"endpoint")
                gap = sum(child[x]-parent[x] for x in cuts if x<=t)
                window = sum((g for f,g in gains.items() if t-1<f<=t+1),F())/2
                check(gap==window,"half-open interval")
                evidence &= gap>=0
            result = ordered(gains)
            check(result==evidence,"order")
            if fees[-1]-fees[0]<=2:
                simple = all(sum(directions[:i])>=0 and sum(directions[i:])>=0
                             for i in range(len(fees)+1))
                check(result==simple,"prefix and suffix")
            for alpha in (F(1,100),F(1,20),F(1,2),F(1)):
                check(not result or upper_tail(child,alpha)<=upper_tail(parent,alpha),"CVaR")
                cvar_comparisons += int(result)
            records += 1
            ordered_count += int(result)
            positive_fails += int(sum(gains.values())>0 and not result)
    # Positive mean alone loses control of the high-fee tail.
    p = {1:F(1,10),F(-1,2):F(1,20),0:F(17,20)}
    q = {-1:F(1,10),F(3,2):F(1,20),0:F(17,20)}
    delta = sum(x*v for x,v in p.items())-sum(x*v for x,v in q.items())
    cp,cq = upper_tail(p,F(1,20)),upper_tail(q,F(1,20))
    check(delta==F(1,10) and cp==1 and cq==F(3,2),"two fees")
    return dict(contracts=records,ordered=ordered_count,positive_mean_but_order_fails=positive_fails,
                cvar_comparisons=cvar_comparisons,example=dict(mean_gain=str(delta),
                parent=str(cp),child=str(cq),J_gain=str(delta+(cp-cq)/4)))


if __name__=="__main__":
    print(json.dumps(exercise(),sort_keys=True))
