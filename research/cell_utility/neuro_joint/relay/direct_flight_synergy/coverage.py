from math import factorial
from ..direct_flight.simulator import check
from .links import cheapest,original,INF

TYPES = ("local","peer_complete","buyer_plus_peer","two_external","either_pair")


def suppliers(q):
    return tuple(i for i in range(8) if i != q.buyer)


def masks(q):
    return [s for s in range(256) if not s >> q.buyer & 1]


def minimal(winners):
    out = []
    for s in sorted(winners,key=lambda x:(x.bit_count(),x)):
        if not any((r & s)==r for r in out):
            out.append(s)
    return out


def exact(q,own,past,parts):
    """Compute every threshold and price using both raw legs and their projections."""
    choices = suppliers(q)
    valid = masks(q)
    values = {}
    for s in valid:
        legs,options = set(own),set(parts[q.buyer])
        for i in choices:
            if s >> i & 1:
                legs.update(past[i])
                options.update(parts[i])
        raw = original(q,legs)
        check(raw == cheapest(options,q.price),"coalition price")
        values[s] = raw != INF
    supports = minimal(s for s in valid if values[s])
    check(supports and max(s.bit_count() for s in supports) <= 2,"size two suffices")
    for s in valid:
        check(values[s] == any((s & r)==r for r in supports),"coverage reconstruction")
    weights = [0]*8
    for i in choices:
        for s in valid:
            if s >> i & 1:
                continue
            n = s.bit_count()
            weights[i] += (int(values[s|1<<i])-int(values[s]))*factorial(n)*factorial(6-n)
    check(min(weights) >= 0 and sum(weights) == 5040*int(not values[0]),"one sale")
    complete = sum(1 << i for i in choices if original(q,past[i]) != INF)
    single = sum(s for s in supports if s.bit_count() == 1)
    double = [s for s in supports if s.bit_count()==2]
    if values[0]:
        tag = 0
    elif complete:
        tag = 1
    elif single and double:
        tag = 4
    elif single:
        tag = 2
    else:
        tag = 3
    return dict(kind=TYPES[tag],supports=supports,complete=complete,one=single,two=double,
                shares=weights,buyer=q.buyer,winning=sum(values.values()))
