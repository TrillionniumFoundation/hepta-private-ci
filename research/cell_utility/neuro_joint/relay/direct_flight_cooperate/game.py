"""Integer-valued games on the eight enrolled endpoints."""
from itertools import combinations
from math import factorial
from ..direct_flight.simulator import check,digest
from ..direct_flight_withdraw.protocol import Counterfactual

BITS = tuple(1<<i for i in range(8))
MASKS = tuple(range(256))
FIELDS = ("events","wire","writes","questions","wasted")
METRICS = ("hits","net","net8","net32")
ORDERS = factorial(8)


class Supply(Counterfactual):
    def __init__(self,key,edges,mask):
        check(mask in MASKS,"mask")
        absent = [i for i,b in enumerate(BITS) if not b&mask]
        super().__init__(key,edges,None if not absent else absent[0] if len(absent)==1 else -1)
        self.active = mask

    def offer(self,i,book):
        return super().offer(i,book) if self.active>>i&1 else ((),{},{})

    def step(self,t,orders,books,root_cell,up,down,reverse):
        root = root_cell if self.active&1 else None
        super().step(t,orders,books,root,up,down,reverse)

    def extract(self,events):
        counts = self.totals()
        check(all(not m&~self.active for e,m in self.root.sales),"no inactive participant")
        lost = sum(n for (_,receiver),n in self.root.history.attempts.items()
                   if not self.active>>receiver&1)
        check(0<=lost<=counts[17],"directed counts")
        if self.active.bit_count()>=7:
            check(lost==self.wasted,"single supplier loss")
        sales = sum(1<<events.index(e) for e,m in self.root.sales)
        check(sales.bit_count()==counts[0],"one right")
        return [sales,counts[10],counts[7],counts[17],lost]


def score(row):
    e,wire,writes,_,_ = row
    hit = e.bit_count()
    base = 1000*hit-wire
    return (hit,base,base-8*writes,base-32*writes)


def graph(values):
    check(len(values)==256 and not values[0],"normalized")
    marginal = [0]*8
    first = [0]*3
    second = [0]*3
    levels = [[0]*3 for _ in range(8)]
    low,high = None,None
    stable = [0]*256
    stable[0] = 1
    for mask in MASKS:
        n = mask.bit_count()
        missing = [b for b in BITS if not b&mask]
        for bit in missing:
            delta = values[mask|bit]-values[mask]
            first[1+(delta>0)-(delta<0)] += 1
            levels[n][1+(delta>0)-(delta<0)] += 1
            marginal[bit.bit_length()-1] += delta*factorial(n)*factorial(7-n)
            item = [delta,mask,bit.bit_length()-1]
            low = item if low is None else min(low,item)
            high = item if high is None else max(high,item)
            if delta>=0:
                stable[mask|bit] += stable[mask]
        for i,j in combinations(missing,2):
            delta = values[mask|i|j]-values[mask|i]-values[mask|j]+values[mask]
            second[1+(delta>0)-(delta<0)] += 1
    check(sum(first)==1024 and sum(second)==1792,"cube")
    check(sum(marginal)==ORDERS*values[-1] and 0<=stable[-1]<=ORDERS,"permutations")
    return dict(marginal=marginal,edge=first,levels=levels,pair=second,
                drops=ORDERS-stable[-1],low=low,high=high)


def guards(records):
    """Smallest supplier roster preserving the full roster's hits under any one exit."""
    target = records[-1][0]
    covers = [e&target==target for e,*_ in records]
    guarded = [m for m in MASKS if covers[m] and all(covers[m^b] for b in BITS if m&b)]
    # The full roster may miss events obtainable elsewhere. Keep both claims distinct.
    union = 0
    for e,*_ in records:
        union |= e
    universal = [n for n in range(9) if all(covers[m] for m in MASKS if m.bit_count()>=n)]
    return [min(guarded,key=lambda m:(m.bit_count(),m),default=-1),
            min(universal),union.bit_count(),max(r[0].bit_count() for r in records)]


def summarize(records,gate):
    check(len(records)==256 and records[0]==[0]*len(FIELDS),"empty")
    values = list(zip(*map(score,records),strict=True))
    out = {k:graph(v) for k,v in zip(METRICS,values,strict=True)}
    if gate:
        for m in MASKS:
            union = 0
            for b in BITS:
                if m&b:
                    union |= records[b][0]
            check(union==records[m][0],"gate is union coverage")
        check(not out["hits"]["edge"][0] and not out["hits"]["pair"][2],"gate monotonicity")
    return dict(receipt=digest(records),guard=guards(records),games=out)
