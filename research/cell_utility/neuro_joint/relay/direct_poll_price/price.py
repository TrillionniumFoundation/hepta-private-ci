"""Deterministic worst additive wire cost for a single forced poll decision."""
from fractions import Fraction as F
from ..direct_tick_fold.codec import size
from ..direct_repeated.study import check


def bands(state,i,gap):
    p,m,s,d = state
    check(m>0 and 0<=p<=m and min(s,d)>=0,"parameters")
    for k in range(s+d+1):
        h = k+min(d,k)
        yield ((F(p,m+h),-i),(F(p+h,m+h),-i),2+int(gap>=70)+size(s+d,k))


def formula(inputs,gaps):
    profiles = [list(bands(state,i,gaps[i])) for i,state in enumerate(inputs)]
    L = [v[-1][0] for v in profiles]
    U = [v[-1][1] for v in profiles]
    t = -max(L)[1]
    H = tuple(sorted((i for i,u in enumerate(U) if u>U[t]),key=U.__getitem__,reverse=True))
    W = tuple(i for i,u in enumerate(U) if L[t]<u<U[t])
    if not W:
        return dict(optimal=0,upper=0,rivals=0,first=list(H),then=[],center=t,empty=True)
    # Costs conditional on finishing below or above the greatest lower endpoint.
    a,b,mn = {},{},{}
    for i in W:
        low = [q for l,h,q in profiles[i] if l<L[t]]
        high = [q for l,h,q in profiles[i] if h>L[t]]
        a[i],b[i],mn[i] = max(low),max(high),min(low)
    upper = terminal = 0
    for l,h,q in profiles[t]:
        r = q-int(gaps[t]>=70)
        upper = max(upper,r-sum(mn[i] for i in W if U[i]<l))
        terminal = max(terminal,sum(a[i] for i in W if U[i]<h)-r)
    order = sorted(W,key=lambda i:(a[i]-b[i],i))
    peak = elapsed = 0
    for i in order:
        peak = max(peak,elapsed+b[i])
        elapsed += a[i]
    rivals = max(terminal,peak)
    return dict(optimal=min(upper,rivals),upper=upper,rivals=rivals,
                first=list(H),then=order,center=t,all_low=terminal,first_high=peak,empty=False)
