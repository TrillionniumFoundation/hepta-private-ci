"""A single intersection-union test for the frozen whole-trajectory route.

Only a global rejection can support simultaneous improvement. Each comparison
uses paired worlds. Integer moment differences are piecewise quadratic in
the loss threshold and cost O(atoms + thresholds) to accumulate.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import accumulate

from nine_marginal import K, LAWS, SPLITS, check, floor, present, subtract
from nine_route import KEYS, DEN

ARMS = ("e6", "full_mlp_adam_side", "naive_q46_b17_side")
WEIGHTS = (5, 11)
RATE = 800
LOW = -RATE
LIMIT = {"iid":1221, "ood":1641}
ETA = {"iid":946, "ood":896, "pooled":941}
EPS = Q(1, 1<<20)
PAD = 2 * int(EPS*K)
CUT = 5
SCALE = 10**12


def ceil(x):
    return -floor(-x)


def lower_log(a, b, bound):
    # x = 2*y/(3*bound), log(1+x) >= x-x*x for x >= -2/3.
    return Q(6*bound*a - 4*b, 9*bound*bound)


def weight(values):
    a,b = values
    return (WEIGHTS[0]*a + WEIGHTS[1]*b)/DEN


class Data:
    def __init__(self, split, records):
        self.split = split
        check(set(records)==set(ARMS),"fixed arms")
        p,a,b = (records[x] for x in ARMS)
        self.mean = weight((a[0],b[0])) - p[0]
        self.calls = p[1] - weight((a[1],b[1]))
        self.positive = Counter()
        self.negative = Counter()
        self.raw = []
        for j,(m,n,atoms) in enumerate((p,a,b)):
            check(1<=n<=7 and Q(-LIMIT[split],RATE)<=m<=1,"moment support")
            dest = self.negative if j else self.positive
            table = []
            for u,t in atoms:
                x = -u*RATE
                check(LOW<=x<=LIMIT[split] and 0<t<=1,"atom support")
                raw = floor(K*t)
                if j:
                    mass = ceil(t*K*WEIGHTS[j-1]/DEN)
                    dest[ceil(x-EPS)] += mass
                else:
                    dest[floor(x+EPS)] += raw
                table.append((-u,raw))
            self.raw.append(table)

    def offset(self, eta):
        v = sum((k-eta)*w for k,w in self.negative.items() if k>eta)
        return -eta*K - PAD - 20*min(v,max(0,LIMIT[self.split]-eta)*K)


def segments(rows, eta, upper):
    """Disjoint inclusive integer intervals with y(k)=a+b*k in K lattice units."""
    t = Counter()
    a = 0
    for r in rows:
        t.update(r.positive)
        a += r.offset(eta)
    a += 20*sum(k*v for k,v in t.items())
    b = len(rows)*K - 20*sum(t.values())
    left = LOW
    for key in sorted(t):
        if key>left:
            yield left,key-1,a,b
        left = key
        a -= 20*key*t[key]
        b += 20*t[key]
    yield left,upper,a,b


class Moments:
    def __init__(self, upper):
        self.upper = upper
        self.diff = [[0]*(upper-LOW+2) for _ in range(5)]

    def add(self, rows, eta):
        for l,r,a,b in segments(rows,eta,self.upper):
            for lane,v in zip(self.diff,(a,b,a*a,2*a*b,b*b),strict=True):
                lane[l-LOW] += v
                lane[r+1-LOW] -= v

    def items(self):
        it = zip(*(accumulate(s) for s in self.diff),strict=True)
        for k,(a,b,c,d,e) in enumerate(it,LOW):
            if k>self.upper:
                check(not any((a,b,c,d,e)),"difference sentinel")
                return
            yield k,a+b*k,c+k*(d+e*k)


class Empirical:
    def __init__(self):
        self.count = 0
        self.gains = [0,0]
        self.table = [Counter(), Counter()]

    def add(self,r):
        self.count += 1
        self.gains[0] += floor(K*r.mean)
        self.gains[1] += floor(K*r.calls)
        for j,atoms in enumerate(r.raw):
            mul = (DEN,*WEIGHTS)[j]
            for loss,n in atoms:
                self.table[int(j>0)][loss] += n*mul

    def tail(self,table):
        total = self.count*K*DEN
        rest = total-sum(table.values())
        check(0<=rest and 20*rest<total,"omitted mass")
        def end(worst):
            left = total
            area = Q(0)
            for loss in sorted(table,reverse=True):
                n = 20*(table[loss]+(rest if loss==worst else 0))
                v = min(left,n)
                area += loss*v
                left -= v
                if not left:
                    return area/total
            raise ValueError("missing mass")
        return end(min(table)),end(max(table))

    def report(self):
        def enclose(a):
            return Q(a,self.count*K),Q(a+self.count,self.count*K)
        x,z = map(enclose,self.gains)
        r,s = map(self.tail,self.table)
        y = subtract(r,s)
        j = tuple(x[i]+y[i]/4+z[i]/100 for i in (0,1))
        return list(map(present,(x,y,z,j)))


class Panel:
    def __init__(self, key):
        self.key = key
        cohort,_ = key
        self.splits = SPLITS if cohort=="pooled" else (cohort,)
        self.limits = [LIMIT[s] for s in self.splits]
        self.eta = ETA[cohort]
        self.mom = Moments(max(self.limits))
        self.stats = [[0,0],[0,0]]
        self.bounds = (ceil(Q(K*sum(u+RATE for u in self.limits),RATE))+len(self.splits),
                       6*K*len(self.splits))
        self.empirical = Empirical()
        self.n = 0

    def add(self, rows):
        check(tuple(r.split for r in rows)==self.splits,"pair components")
        self.n += 1
        for r in rows:
            self.empirical.add(r)
        for i,lane in enumerate(("mean","calls")):
            x = sum(floor(K*getattr(r,lane)) for r in rows)
            check(abs(x)<=self.bounds[i],"summand")
            self.stats[i][0] += x
            self.stats[i][1] += x*x
        self.mom.add(rows,self.eta)

    def bound(self,k):
        # Capping an upper enclosure at the support bound keeps it an upper bound.
        negative = sum((self.eta-k)*K+PAD+
                       20*max(0,u-self.eta)*K for u in self.limits)
        positive = sum((k-self.eta)*K+20*max(0,u-k)*K for u in self.limits)
        return max(negative,positive)

    def report(self):
        linear = [lower_log(a,b,x) for (a,b),x in zip(self.stats,self.bounds,strict=True)]
        risk = []
        for k,a,b in self.mom.items():
            w = self.bound(k)
            check(a*a<=self.n*b and b<=self.n*w*w,"power sums")
            risk.append((lower_log(a,b,w),k))
        val,idx = min(risk)
        margins = (linear[0],val,linear[1])
        return dict(pairs=self.n,cohort=self.key[0],law=self.key[1],eta=self.eta,
                    log_lower_floor=[floor(x*SCALE) for x in margins],
                    above=[x>CUT for x in margins],worst_k=idx,thresholds=len(risk),
                    risk_above=sum(int(x>CUT) for x,_ in risk),empirical=self.empirical.report())


def panels():
    return {key:Panel(key) for key in KEYS}


def update(state, pair):
    for law in LAWS:
        rows = [Data(s,pair[s][law]) for s in SPLITS]
        for r in rows:
            state[r.split,law].add([r])
        state["pooled",law].add(rows)


def finish(state):
    check(list(state)==KEYS and len({p.n for p in state.values()})==1,"all panels")
    rows = [x.report() for x in state.values()]
    return dict(log_scale=SCALE,display_scale=10**18,rows=rows,
                joint=all(all(r["above"]) for r in rows),threshold=CUT)
