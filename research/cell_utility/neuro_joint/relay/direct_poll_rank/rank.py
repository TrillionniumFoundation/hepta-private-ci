"""One-step regret against minimal interval certificates."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from ..direct_tick_fold.codec import size
from ..direct_repeated.study import check


def pair(fn,items):
    return tuple(fn(column) for column in zip(*items,strict=True))


class Audit:
    def __init__(self,inputs,gaps,ready):
        # Inputs are fixed numerator, fixed mass, pending unit count, pending double count.
        self.n = len(inputs)
        self.all = tuple(range(self.n))
        self.pending = tuple(i for i in self.all if sum(inputs[i][2:]))
        self.mask = sum(1<<i for i in self.pending)
        self.esc = tuple(int(gap>=70) for gap in gaps)
        lo,hi,fee,answers,ratio,peak = [],[],[],[],[],[]
        for i,(p,m,s,d) in enumerate(inputs):
            a,b = ready[i]
            check(0<=a<=s and 0<=b<=d and m>0 and 0<=p<=m,"weights")
            lo.append((F(p,m+s+2*d),-i))
            hi.append((F(p+s+2*d,m+s+2*d),-i))
            ratio.append((F(s+2*d,m+s+2*d),-i))
            fee.append(2+self.esc[i]+size(s+d,a+b))
            peak.append(2+self.esc[i]+max(size(s+d,k) for k in range(s+d+1)))
            answers.append(tuple((F(p+z,m+a+2*b),-i) for z in range(0,a+2*b+1,1 if a else 2)))
        self.lo,self.hi,self.fee,self.answers = lo,hi,fee,answers
        self.mass = tuple(sorted(self.pending,key=ratio.__getitem__,reverse=True))
        self.upper = tuple(sorted(self.pending,key=hi.__getitem__,reverse=True))
        self.t = -max(lo)[1]
        t = self.t
        self.weak = tuple(i for i in self.pending if lo[t]<hi[i]<hi[t])
        self.exact = (int(bool(self.weak)),min(fee[t]-self.esc[t],sum(fee[i] for i in self.weak)))
        self.universal_cap = min(peak[t]-self.esc[t],sum(peak[i] for i in self.weak))

    def forced(self,world,mask):
        low = tuple(world[i] if mask>>i&1 else self.lo[i] for i in self.all)
        high = tuple(world[i] if mask>>i&1 else self.hi[i] for i in self.all)
        winner = -max(low)[1]
        return winner if all(j==winner or low[winner]>high[j] for j in self.all) else None

    def cost(self,mask,w):
        n = mask.bit_count()
        price = sum(self.fee[i] for i in self.pending if mask>>i&1)
        return n,price+1+(0 if mask>>w&1 else self.esc[w])

    def minimum(self,world):
        choices = []
        for mask in range(1<<self.n):
            if mask&~self.mask:
                continue
            w = self.forced(world,mask)
            if w is not None:
                check(w==-max(world)[1],"invariant winner")
                choices.append(self.cost(mask,w))
        return pair(min,choices)

    def ordered(self,world,order):
        mask = 0
        for i in order:
            if self.forced(world,mask) is not None:
                break
            mask |= 1<<i
        w = self.forced(world,mask)
        check(w is not None,"forced")
        return mask,self.cost(mask,w)

    def observed(self,world):
        values = [self.minimum(world)]
        for order in (self.mass,self.upper):
            values.append(self.ordered(world,order)[1])
        return tuple((a-values[0][0],b-values[0][1]) for a,b in values[1:])

    def solve(self):
        worlds = list(product(*self.answers))
        minima = [self.minimum(w) for w in worlds]

        @lru_cache(None)
        def visit(mask,subset):
            w = self.forced(worlds[subset[0]],mask)
            if w is not None:
                c = self.cost(mask,w)
                gap = pair(max,[(c[0]-minima[k][0],c[1]-minima[k][1]) for k in subset])
                check(min(gap)>=0,"oracle")
                return gap,gap,gap
            costs = {}
            for i in self.pending:
                if mask>>i&1:
                    continue
                parts = {}
                for k in subset:
                    parts.setdefault(worlds[k][i],[]).append(k)
                results = [visit(mask|1<<i,tuple(keys)) for keys in parts.values()]
                costs[i] = tuple(pair(max,group) for group in zip(*results,strict=True))
            return (pair(min,[v[0] for v in costs.values()]),
                    costs[next(i for i in self.mass if i in costs)][1],
                    costs[next(i for i in self.upper if i in costs)][2])

        rows = visit(0,tuple(range(len(worlds))))
        visit.cache_clear()
        check(rows[2][0]<=1 and rows[2][1]<=self.fee[self.t]-self.esc[self.t],"descending U")
        check(all(b>=a for v in rows[1:] for a,b in zip(rows[0],v,strict=True)),"lower bound")
        return rows,len(worlds)
