"""A rational affine majorant and realized audit-only purchase paths."""
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_online.blend import clip,objective
from ..direct_cancel_reach.attainable import direction


GRID = 10**12


def intervals(rows,h):
    out = []
    for i in range(len(rows)):
        endpoints = []
        for sign in (-1,1):
            H,v = direction(rows[:i],h,sign)[-1]
            endpoints.append(clip(sign*v/H))
        out.append(tuple(endpoints))
    return out


def outward(a,b,l,r):
    slope = F(round(GRID*a),GRID)
    y = GRID*(b+max((a-slope)*l,(a-slope)*r))
    offset = F(-(-y.numerator//y.denominator),GRID)
    check(all(slope*t+offset>=a*t+b for t in (l,r)),"round")
    return slope,offset


def upper(rows,domains,h,p,anchors):
    n = len(rows)
    s,b = F(0),F(0)
    future = [F(0)]*n
    for i in reversed(range(n)):
        c,g,count = rows[i]
        l,r = domains[i]
        z = anchors[i]
        future[i] = s
        def optional(x):
            return max(F(0),s*(g-c*x)/(1+c)-p*count)
        left,right = optional(l),optional(r)
        gradient = (right-left)/(r-l) if r!=l else F(0)
        slope = s+gradient+2*(g-c*z)
        bias = b+left-gradient*l+objective(c,g,h)+c*z*z
        s,b = outward(slope,bias,l,r)
    return s*h+b,future


def path(rows,terms,h,p,slopes=None):
    C,G,gain = F(0),F(0),F(0)
    positions,subset = [],[]
    fee = F(0)
    for i,(c,g,n) in enumerate(rows):
        x = clip((h+G)/(1+C))
        after = clip((h+G+g)/(1+C+c))
        positions.append(x)
        gain += objective(c,g,h)-objective(c,g,x)
        if slopes is None:
            Cs,Gs,cap = terms[i]
            delta = objective(Cs,Gs,x)-objective(Cs,Gs,after)
        else:
            delta = slopes[i]*(after-x)
        if delta>p*n:
            subset.append(i)
            C += c
            G += g
            fee += p*n
    return positions,gain-fee,subset


def trial(rows,terms,domains,h,p,lower,higher,rounds=3):
    mids = [(l+r)/2 for l,r in domains]
    z,greedy,_ = path(rows,terms,h,p)
    best = max(lower,greedy)
    smallest = None
    for anchors in [len(rows)*[h],mids]:
        cap,_ = upper(rows,domains,h,p,anchors)
        smallest = cap if smallest is None else min(smallest,cap)
    for _ in range(rounds):
        cap,slopes = upper(rows,domains,h,p,z)
        smallest = min(smallest,cap)
        z,gain,_ = path(rows,terms,h,p,slopes)
        best = max(best,gain)
    check(best<=min(higher,smallest),"safe")
    return dict(single=lower,greedy=greedy,lower=best,old=higher,affine=smallest,
                upper=min(higher,smallest),gap=min(higher,smallest)-best)
