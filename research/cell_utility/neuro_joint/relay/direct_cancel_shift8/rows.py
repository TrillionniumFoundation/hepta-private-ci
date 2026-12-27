"""One reader's causal status counts. All exact checks use Python integers."""
from math import exp,fsum,isfinite,log
from ..direct_repeated.study import check
from ..direct_cancel_wealth18.weights import allocate,Q


CAPS = (0,8,32)
PILOTS = ("isolated","ring","dense")
SETUP = dict(isolated=0,ring=368,dense=644)
SYNC = (0,8)
MODES = ("direct","logit")
Z = (0,0,0)


def counts(row):
    check(len(row)==3 and all(type(v) is int and v>=0 for v in row),"counts")


def add(a,b):
    return (a[0]+b[0],a[1]+b[1],a[2]+b[2])


def difference(a,b):
    d = (a[0]-b[0],a[1]-b[1],a[2]-b[2])
    counts(d)
    return d


def quantize(mass):
    counts(mass)
    n = sum(mass)
    check(n>0,"empty")
    parts = [divmod(Q*v,n) for v in mass]
    return allocate([x for x,y in parts],[y for x,y in parts],Q)


def floating(p):
    check(all(isfinite(x) and x>0. for x in p) and abs(fsum(p)-1)<1e-12,"logits")
    pairs = [x.as_integer_ratio() for x in p]
    n = max(b for a,b in pairs)
    return quantize(tuple(a*(n//b) for a,b in pairs))


def softmax(logits):
    h = max(logits)
    weights = tuple(exp(v-h) for v in logits)
    total = fsum(weights)
    return tuple(v/total for v in weights)


class Posterior:
    def __init__(self,raw,cap):
        counts(raw)
        check(cap in CAPS,"cap")
        self.pseudo = add(raw,(1,1,1))
        self.n = sum(self.pseudo)
        self.alpha = self.n if cap==0 else min(self.n,cap)
        self.fresh = Z
        self.a = tuple(v*self.alpha for v in self.pseudo)
        self.b = self.n*self.alpha
        self.logits = tuple(log(v/self.n) for v in self.pseudo)
        self.prob = softmax(self.logits)
        self.steps = 0
        self.seen = 0

    def predict(self):
        return quantize(self.a),floating(self.prob)

    def receive(self,d):
        counts(d)
        size = sum(d)
        if not size:
            return
        n = self.n
        acquired = add(self.fresh,d)
        mass = self.alpha+sum(acquired)
        b = n*mass
        a = tuple(self.alpha*v+n*k for v,k in zip(self.pseudo,acquired,strict=True))
        check(sum(a)==b and b==self.b+n*size,"normalization")
        # CE covector u_i = -d_i b_old / a_old_i. Retain the exact
        # rational products p_i u_i in coordinate form before summing.
        weighted = []
        for last,v in zip(self.a,d,strict=True):
            num,den = -v*self.b*last,last*self.b
            value,remainder = divmod(num,den)
            check(remainder==0,"natural cancellation")
            weighted.append(value)
        scale = sum(weighted)
        for j,v in enumerate(d):
            ordinary = size*self.a[j]-v*self.b
            natural = weighted[j]*self.b-self.a[j]*scale
            check(ordinary==natural,"simplex gradient")
            check(self.a[j]*b-n*ordinary==a[j]*self.b,"direct identity")
        self.logits = tuple(z-(size*p-v)/mass for z,p,v in zip(self.logits,self.prob,d,strict=True))
        self.prob = softmax(self.logits)
        self.fresh,self.a,self.b = acquired,a,b
        self.steps += 1
        self.seen += size


def routes():
    return tuple((pilot,s,cap,m) for pilot in PILOTS for s in SYNC for cap in CAPS for m in MODES)


def label(pilot,s,cap,m):
    return f"{pilot}/{s}/{cap}/{m}"


ARMS = routes()
PRIMARY = label("ring",8,8,"direct")
BASIC = tuple(label(p,s,0,"direct") for p in PILOTS for s in SYNC)
TAGS = tuple(label(*r) for r in ARMS)+("calendar",)


class Reader:
    def __init__(self,priors):
        self.rows = {k:[Posterior(priors[p][k],cap) for p in PILOTS for s in SYNC for cap in CAPS]
                     for k in ("1","2","3")}
        self.remote = {k:Z for k in self.rows}
        self.own = {k:Z for k in self.rows}

    def forecast(self,key):
        calendar = (Q,0,0) if key=="1" else (0,Q,0)
        return tuple(item for row in self.rows[key] for item in row.predict())+(calendar,)

    def observe(self,key,value):
        check(value in (0,1,2),"label")
        d = tuple(int(v==value) for v in range(3))
        self.own[key] = add(self.own[key],d)
        for entry in self.rows[key]:
            entry.receive(d)

    def synchronize(self,other):
        deltas = {k:difference(other[k],self.remote[k]) for k in self.rows}
        for k,rows in self.rows.items():
            for i,entry in enumerate(rows):
                if ARMS[2*i][1]:
                    entry.receive(deltas[k])
            self.remote[k] = other[k]

    def inspect(self):
        stats = []
        for k,rows in self.rows.items():
            for i,r in enumerate(rows):
                expected = add(self.own[k],self.remote[k]) if ARMS[2*i][1] else self.own[k]
                check(r.fresh==expected and r.seen==sum(expected),"observation ledger")
                stats.append((r.steps,r.seen))
        return sum(v for v,u in stats),sum(u for v,u in stats)
