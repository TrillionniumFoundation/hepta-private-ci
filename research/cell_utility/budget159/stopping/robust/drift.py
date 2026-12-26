"""Exact extrema for bounded density ratios. A common ordering of the outcomes suffices."""
from fractions import Fraction as F
from ...reproduce import require


def sorted_law(law):
    require(law and min(law.values())>0 and sum(law.values())==1,"pmf")
    return sorted(law.items())


def extreme(points,t,g,upper):
    # Upper shortfall puts extra mass at low returns. Lower shortfall does the reverse.
    v = sum(p*max(0,t-x) for x,p in points)
    w = F(1)
    pick = max if upper else min
    answer = v
    for x,p in (points if upper else reversed(points)):
        add = (g-1)*p
        v += add*max(0,t-x)
        w += add
        answer = pick(answer,v/w)
    return answer


def dominates(old,new,g):
    require(type(g) in (int,F) and g>=1,"density")
    a,b = sorted_law(old),sorted_law(new)
    return all(extreme(a,t,g,False)>=extreme(b,t,g,True) for t in sorted(old.keys()|new.keys()))


def radius(old,new):
    sorted_law(old)
    sorted_law(new)
    if old.keys()!=new.keys():
        return None
    ratio = [new[x]/old[x] for x in old]
    return max(ratio)/min(ratio)


def safe(rows,g):
    higher = False
    for v in ("","_cut"):
        x,y = rows["parent"+v],rows["edit"+v]
        if x is y:
            continue
        if x["calls"]<y["calls"] or not dominates(x["payoff"],y["payoff"],g):
            return False
        higher |= x["calls"]>y["calls"] or x["mean"]<y["mean"]
    return higher
