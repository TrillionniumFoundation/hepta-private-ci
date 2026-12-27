"""Exact integer half-plane reduction for strict/non-strict call decisions."""
from collections import defaultdict
from fractions import Fraction as F


def clip(items):
    """Intersect x >= 0 with a*x + b >= 0 (or > 0 if strict)."""
    p,q,s = 0,1,False
    r,t,u = 1,0,False
    for a,b,strict in items:
        if a>0:
            sign = -b*q-p*a
            if sign>0:
                p,q,s = -b,a,strict
            elif not sign:
                s |= strict
        elif a<0:
            sign = b*t+r*a
            if sign<0:
                r,t,u = b,-a,strict
            elif not sign:
                u |= strict
        elif b<0 or (not b and strict):
            return None
        if p*t>r*q or (p*t==r*q and (s or u)):
            return None
    return F(p,q),s,F(r,t) if t else None,u


def envelope(rows,sign):
    # Upper hull on x >= 0. For minima, build a maximum of negatives.
    best = {}
    for a,b in rows:
        m,n = sign*a,sign*b
        if m not in best or n>best[m]:
            best[m] = n
    stack = []
    for m,n in sorted(best.items()):
        while stack:
            a,b,j = stack[-1]
            cross = F(b-n,m-a)
            if cross>j:
                break
            stack.pop()
        stack.append((m,n,cross if stack else F(0)))
    return [(sign*a,sign*b) for a,b,j in stack]


def project(episode):
    """(label, [(a,b),...]), candidate zero is exactly (0,0)."""
    low,high,rank = [],[],[]
    for y,lines in episode:
        if not y:
            low.extend(lines[1:])
        else:
            m,n = lines[y]
            high.append((m,n))
            for j,(a,b) in enumerate(lines[1:],1):
                if j!=y:
                    rank.append((m-a,n-b,j<y))
    if clip(rank) is None:
        return None
    lower,upper = envelope(low,1),envelope(high,-1)
    together = rank+[(a-m,b-n,True) for a,b in upper for m,n in lower]
    span = clip(together)
    if span is None:
        return None
    x,s,y,t = span
    bounds = [(x.denominator,-x.numerator,s)]
    if y is not None:
        bounds.append((-y.denominator,y.numerator,t))
    return bounds,lower,upper


def line_range(panel,line):
    """Threshold t = m*x+n includes closed lower, excludes open upper."""
    bounds,lower,upper = panel
    m,n = line
    return clip(bounds+[(m-a,n-b,False) for a,b in lower]+[(a-m,b-n,True) for a,b in upper])


def sweep(intervals):
    events = defaultdict(lambda:[0,0,0,0])
    for iv in intervals:
        if iv is None:
            continue
        x,s,y,t = iv
        events[x][int(s)] += 1
        if y is not None:
            events[y][2+int(t)] += 1
    active = best = 0
    witness = F(0)
    points = sorted(events)
    for j,p in enumerate(points):
        add,later,end,earlier = events[p]
        at = active+add-earlier
        if at>best:
            best,witness = at,p
        active = at+later-end
        if active>best:
            best = active
            witness = (p+points[j+1])/2 if j+1<len(points) else p+1
    return best,witness


def solve(episodes):
    panels = [p for e in episodes if (p:=project(e)) is not None]
    cap = 1+max([0]+[abs(i) for p in panels for part in p[1:] for l in part for i in l])
    lines = sorted({(-cap,-cap)}|{l for p in panels for l in p[1]})
    n,x = sweep(line_range(p,(0,0)) for p in panels)
    scale = (n,x,F(0))
    single = both = (0,F(1),F(0))
    for m,b in lines:
        spans = [line_range(p,(m,b)) for p in panels]
        n,x = sweep(spans)
        if n>both[0]:
            both = n,x,m*x+b
        c = sum(1 for s in spans if s and (s[0]<1 or (s[0]==1 and not s[1]))
                and (s[2] is None or s[2]>1 or (s[2]==1 and not s[3])))
        if c>single[0]:
            single = c,F(1),F(m+b)
    return dict(individual=len(panels),anchors=len(lines),both=both,threshold=single,scale=scale)
