"""Exact common phase, projection onto a public counter, and reorder sensitivity."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from ..direct_flight.simulator import check


def ticket(h,b):
    check(1<=b<=256 and 0<=h<b,"phase")
    return bytes([h]) if b>1 else b""


def echoed(tx,receipt,b):
    check(tx==receipt,"no setup")
    if b==1:
        check(not tx,"single route")
        return 0
    check(len(tx)==1 and 0<=tx[0]<b<=256,"header")
    return tx[0]


@dataclass
class CounterState:
    prob:F
    h:int
    n:int
    pos:int = 0
    failed:bool = False

    def select(self,j,reply=None):
        # Either a reliable public reset index or a separately echoed counter.
        check(not self.failed,"retired")
        self.failed = True
        check(0<=j==self.pos<self.n<=256,"reset")
        if reply is not None:
            check(reply==bytes([j]),"counter")
        self.pos += 1
        self.failed = False
        return int((j+self.h)%self.prob.denominator>=self.prob.numerator)


def picks(p,n):
    b = p.denominator
    for h in range(b):
        tx = ticket(h,b)
        first = CounterState(p,h,n)
        second = CounterState(p,echoed(tx,tx,b),n)
        explicit = CounterState(p,h,n)
        assignment = []
        for j in range(n):
            k = first.select(j)
            check(k==second.select(j)==explicit.select(j,bytes([j])),"same choice")
            assignment.append(k)
        yield tuple(assignment)


def extrema(pairs,k):
    """Exactly k placements may take the first policy."""
    check(0<=k<=len(pairs),"count")
    delta = sorted(a-b for a,b in pairs)
    amt = sum(b for a,b in pairs)
    return amt+sum(delta[:k]),amt+sum(delta[len(delta)-k:])


def convolution(pairs,p):
    result = Counter({0:1})
    for row in pairs:
        combined = Counter()
        for value,m in result.items():
            for gain,q in zip(row,(p.numerator,p.denominator-p.numerator),strict=True):
                if q:
                    combined[value+gain] += m*q
        result = combined
    return result


def moments(counts,ref):
    mass = sum(counts.values())
    mu = F(sum(v*w for v,w in counts.items()),mass)
    var = sum(w*(mu-v)**2 for v,w in counts.items())/mass
    lower = F(sum(w for v,w in counts.items() if v<ref),mass)
    return [mu,var,min(counts),max(counts),lower]


def analyze(pairs,p,ref):
    n = len(pairs)
    a,b = p.numerator,p.denominator
    single = Counter()
    single[sum(x for x,y in pairs)] += a
    if b>a:
        single[sum(y for x,y in pairs)] += b-a
    ind = convolution(pairs,p)
    phases = []
    picks_seen = [0]*n
    for order in picks(p,n):
        gain = sum(row[k] for k,row in zip(order,pairs,strict=True))
        for j,u in enumerate(order):
            picks_seen[j] += 1-u
        lo,hi = extrema(pairs,order.count(0))
        check(lo<=gain<=hi,"bound")
        switches = sum(k!=v for k,v in zip(order,order[1:]))
        phases.append((gain,lo,hi,switches))
    check(picks_seen==[a]*n,"marginals")
    total = Counter(x[0] for x in phases)
    modes = [moments(g,ref) for g in (ind,single,total)]
    check(len(set(v[0] for v in modes))==1,"law of total expectation")
    # New order selected after h, before any status.
    order = [F(sum(row[k] for row in phases),b) for k in (1,2)]
    switch = [2*(n-1)*p*(1-p),0,F(sum(row[3] for row in phases),b)]
    return dict(measures=modes,public_phase=order,deterministic=phases[0],switches=switch)
