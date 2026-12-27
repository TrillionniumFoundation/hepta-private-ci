"""Exact one-parameter accuracy intervals for finite score tables."""
from collections import defaultdict
from fractions import Fraction as F


def region(base,slope,y):
    """Return (left, left-closed, right or None, right-closed), or no hit."""
    a,b = F(0),None
    ac,bc = True,False
    for j,z in enumerate(base):
        if j==y:
            continue
        v = base[y]-z
        u = slope[y]-slope[j]
        closed = y<j
        if not u:
            if v<0 or (not v and not closed):
                return None
            continue
        t = -F(v)/u
        if u>0:
            if t>a:
                a,ac = t,closed
            elif t==a:
                ac &= closed
        else:
            if b is None or b>t:
                b,bc = t,closed
            elif t==b:
                bc &= closed
    if b is not None and (b<a or (a==b and not (ac and bc))):
        return None
    return a,ac,b,bc


def contains(r,t):
    if r is None:
        return False
    a,ac,b,bc = r
    return (a<t or a==t and ac) and (b is None or b>t or b==t and bc)


def sweep(regions):
    # A singleton both enters at its endpoint and exits immediately after.
    events = defaultdict(lambda:[[],[],[],[]])
    events[F(0)]
    for i,r in enumerate(regions):
        if r is None:
            continue
        a,ac,b,bc = r
        events[a][1 if ac else 3].append(i)
        if b is not None:
            events[b][2 if bc else 0].append(i)
    points = sorted(events)
    hits = set()
    for j,t in enumerate(points):
        end,begin,after,next_ = events[t]
        hits.difference_update(end)
        hits.update(begin)
        yield t,True,frozenset(hits)
        hits.difference_update(after)
        hits.update(next_)
        inside = (t+points[j+1])/2 if j+1<len(points) else t+1
        yield inside,False,frozenset(hits)
