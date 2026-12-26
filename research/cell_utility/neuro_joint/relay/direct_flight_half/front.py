"""Only an endpoint's own high and observed price history can trigger an upload."""
from collections import defaultdict
from fractions import Fraction
from ..direct_flight.simulator import check
from ..direct_flight_synergy.links import Request,front,relevant,INF
from .codec import valid,LAG


def view(slot,edges,cell,high):
    u,v = edges[slot//3]
    q = Request(0,slot,u,v,high)
    # Direct candidates would not qualify as either leg.
    return front(relevant(q,cell.start.get(u,[])+cell.end.get(v,[])))


def offers(cell,edges):
    rows = []
    rejected = 0
    for k,d in cell.direct.items():
        for piece in view(k,edges,cell,d):
            row = k,*piece,d
            if valid(row):
                rows.append(row)
            elif d >= 65536:
                rejected += 1
    rows.sort(key=lambda r:(Fraction(r[-2],r[-1]),r))
    return rows,rejected


def join(rows):
    """Each pair is returned once by matching its first and second halves."""
    left,right = defaultdict(list),defaultdict(list)
    for i,side,u,time,price,high in rows:
        (right if side else left)[u].append((i,time,price,high))
    for u in left.keys() & right.keys():
        for i,t,a,d in left[u]:
            for j,s,b,e in right[u]:
                if s >= t+LAG:
                    yield i,j,a,b,d,e


def combine(halves,edges,root):
    """All submitted halves have known provenance. Ungated complements have no high."""
    for slot,items in halves.items():
        partial = list(items)
        if root is not None:
            partial.extend((0,*piece,0) for piece in view(slot,edges,root,65536))
        for i,j,a,b,d,e in join(partial):
            if i != j and a+b < max(d,e):
                yield slot,a+b,(1<<i)|(1<<j)


def relax(q,own,past):
    """Offline necessary conditions. No caller supplies these answers to the protocol."""
    rows = []
    maximum = 0
    for i,entry in enumerate(past):
        legs,direct = (own.legs,own.direct) if q.buyer == i else entry
        high = direct.get(q.slot,0)
        maximum = max(maximum,high)
        rows.extend((i,*piece,high) for piece in front(relevant(q,legs)))
    loose = strict = any_high = found = False
    for i,j,p,r,d,e in join(rows):
        if p+r < q.price:
            found = True
            strict |= p+r < max(d,e)
            loose |= p < d or r < e
            any_high |= p+r < maximum
    check(found and (not strict or loose and any_high),"relaxation")
    return int(strict),int(loose),int(any_high)
