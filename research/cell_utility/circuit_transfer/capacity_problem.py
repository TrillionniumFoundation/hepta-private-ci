"""Class-conditional integer histograms and lower-tail utility with exact quotas."""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as F
from math import lcm
from capacity_flow import check,solve

N = 10
STOP = N
LEFT,RIGHT = -199,250
FULL = tuple(range(N))
HUB = (1,3)


def grouped(panel,idx):
    check(len(panel.clients)==N,"paired panel")
    groups = {}
    for i,row in enumerate(panel.responses):
        for k in idx:
            bit,c = row[k]
            check(bit in (0,1) and type(c) is int and 1<=c<=250,"score range")
            if not bit:
                groups.setdefault((i,bisect_right((16,32,64,128),c)),[]).append(k)
    return {g:groups[g] for g in sorted(groups)}


def demand(panel,idx):
    return {g:len(q) for g,q in grouped(panel,idx).items()}


def histogram(row,which):
    return Counter(200*row[k][0]-row[k][1] for k in which)


class Atom:
    def __init__(self,h):
        self.keys = sorted(h)
        self.counts = [0]
        self.sums = [0]
        for k in self.keys:
            check(-RIGHT<=k<=-LEFT and h[k]>0,"distribution")
            self.counts.append(self.counts[-1]+h[k])
            self.sums.append(self.sums[-1]+k*h[k])
        self.d = self.counts[-1]
        check(self.d>0,"empty distribution")

    def value(self,t,risk):
        base = self.sums[-1]-4*self.d
        if not risk:
            return base
        k = bisect_right(self.keys,-t)
        return base+5*(self.sums[k]+t*self.counts[k])


class Problem:
    def __init__(self,training,idx,sizes,prior=32):
        check(sizes and all(d>0 and type(d) is int for d in sizes.values()),"batch")
        self.keys = sorted(sizes)
        self.d = [sizes[g] for g in self.keys]
        self.f = sum(self.d)
        trained = grouped(training,idx)
        pooled = [[k for g,items in trained.items() if g[0]==i for k in items] for i in FULL]
        self.atoms = []
        for g in self.keys:
            i,b = g
            check(i in FULL and b in range(5),"group")
            tasks = trained.get(g,[])
            total = len(pooled[i])
            cols = {}
            if total:
                for j,row in enumerate(training.responses):
                    if i!=j:
                        h = histogram(row,tasks)
                        z = histogram(row,pooled[i])
                        cols[j] = Atom({r:total*h[r]+prior*z[r] for r in z if h[r] or prior})
            self.atoms.append(cols)
        self.scale = lcm(*(x.d for row in self.atoms for x in row.values()))
        self.mass = self.scale*self.f

    def edges(self,t,risk,choices):
        stop = (-2-(5*max(-t,0) if risk else 0))*self.scale
        return [{**{j:a.value(t,risk)*(self.scale//a.d) for j,a in row.items() if j in choices},
                 STOP:stop} for row in self.atoms]

    def cap(self,capped):
        return [((self.f+3)//4 if capped else self.f)]*N+[self.f]

    def fit(self,risk=True,capped=True,choices=FULL):
        cap = self.cap(capped)
        def evaluate(t):
            value,x,v = solve(self.d,cap,self.edges(t,risk,choices))
            return 4*value-t*self.mass,x,v
        (score,selected,take),queries = refine(evaluate,self.mass,risk)
        chosen = [[(j,row[j]) for j in sorted(row)] for row in take]
        return dict(estimate=str(F(score,800*self.mass)),t=selected,flow=chosen,
                    bounds=queries)


def refine(evaluate,mass,risk=True):
    # For a fixed table this is a concave piecewise-linear function of t.
    # The maximum over tables need not be concave.
    bounds = []
    values = {}
    best = None
    def see(t):
        nonlocal best
        value,x,v = evaluate(t)
        values[t] = value
        bounds.append([t,value,v])
        if best is None or value>best[0]:
            best = value,t,x
    if risk:
        for t in (LEFT,RIGHT,0):
            see(t)
        while True:
            peaks = sorted(values)
            high,guess = best[0],None
            for l,r in zip(peaks,peaks[1:]):
                for t in range(l+1,r):
                    ceiling = min(values[l]+19*mass*(t-l),values[r]+mass*(r-t))
                    if ceiling>high:
                        high,guess = ceiling,t
            if guess is None:
                break
            see(guess)
    else:
        see(0)
    return best,bounds
