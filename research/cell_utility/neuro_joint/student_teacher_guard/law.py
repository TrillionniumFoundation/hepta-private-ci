"""Score the fixed decisions. Enumerate position-specific item laws separately from training."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from . import panel

p,d,check = panel.p,panel.d,panel.check
z = d.i.p
N = len(d.i.c.POLICIES)
RATES = (F(0),p.RADIUS,F(1))


@lru_cache
def fields(size):
    if not size:
        return z.independent("color")
    counts = Counter()
    for items in product(range(12),repeat=size):
        event = int(any(v<3 for v in items)),int(any(v%3==0 for v in items)),int(0 in items)
        counts[event] += z.DEN//12**size
    check(counts.total()==z.DEN and counts[0,0,0]*2**size==z.DEN)
    return counts


def weights(world,sizes):
    check(len(sizes)==4)
    if world.kind=="blind":
        return z.DEN**3
    total = 1
    for j,row in enumerate(world.observed):
        if (1<<j)!=world.truth:
            total *= fields(sizes[j])[row[4:]]
    return total


def scan(lookup,sizes):
    grouped = Counter()
    for world,scores in lookup.items():
        if (sizes is None)==(world.kind=="blind"):
            grouped[scores] += weights(world,sizes or (0,)*4)
    total = grouped.total()
    check(total==24*z.DEN**3)
    table = tuple(F(sum(row[k]*w for row,w in grouped.items()),total) for k in range(N))
    counts_x,counts_y = Counter(),Counter()
    for scores,w in grouped.items():
        counts_x[p.cue(scores)] += F(w,total)
        counts_y[p.gain(scores)] += F(w,total)
    if sizes is None:
        check(counts_x=={0:F(1,6),1:F(1,2),3:F(1,3)} and p.gain(table)==F(1,3))
    else:
        a,b = (F(fields(k)[0,0,0],z.DEN) for k in sizes[:2])
        check(counts_x[-1]==a/4+a*b/6 and set(counts_x)<={-1,0})
        check(counts_y[-97]==counts_y[3]==a*b/12 and set(counts_y)<={-97,0,3})
        check(p.gain(table)==-F(47,6)*a*b)
    return table


class Population:
    def __init__(self):
        source = d.i.branch(z.build(),"original")
        self.lookup = {world:d.i.baseline(world)[0] for world in source}
        self.blind = scan(self.lookup,None)
        self.color = [scan(self.lookup,(k,)*4) for k in range(4)]
        for a,b in product((1,2,3),repeat=2):
            scan(self.lookup,(a,b,2,3))
        check(min(p.gain(scores) for scores in self.lookup.values())==-97)
        check(max(p.gain(scores) for scores in self.lookup.values())==3)
        self.worst = self.color[1]
        check(p.gain(self.worst)==-F(47,24))

    @lru_cache
    def table(self,rate,size,shift):
        check(0<=rate<=256 and 0<=size<=3 and 0<=shift<=1)
        fresh = F(rate,256)
        weights = ((1-shift)*(1-fresh),(1-shift)*fresh,shift)
        return tuple(sum(a*b for a,b in zip(vals,weights,strict=True))/100
                     for vals in zip(self.blind,self.color[size],self.worst,strict=True))

    def verify(self,previous):
        matched = 0
        for key,(rate,size) in panel.CASES.items():
            table = self.table(rate,size,0)
            for action,value in previous["results"][key]["scores"].items():
                check(table[int(action)]==F(value["unclear"]))
                matched += 1
        return dict(verified=matched,worlds=len(self.lookup),identities=14,
                    extreme_gain=str(p.gain(self.worst)/100),best_gain=str(p.gain(self.blind)/100),
                    extreme_cue=str(p.cue(self.worst)),best_cue=str(p.cue(self.blind)))
