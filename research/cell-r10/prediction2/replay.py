"""Independent rolling clock, bounded-error reserves and radius auction. Python >=3.9."""
import csv, hashlib, itertools, json, math, statistics, sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent / 'forecast'
TAGS = ['colab', 'kaggle', 'm4']
METHODS = ['max96', 'free', 'unit', 'double', 'pick']
HEAD = ('set seq h delay allow method arrived misses max_excess_x10 reviewed forced '
        'width_milli cost_milli baseline_abs point_abs peak_direct_excess_x10 stopped').split()


def verify_files(where, manifest):
    for line in (ROOT / manifest).read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((where / name).read_bytes()).hexdigest() == digest, name


def price(r, s):
    return (1000*r)//s


def ceiling(w, s):
    return ((w+1)*s-1)//1000


def search(errors, scale):
    """Return minimizers for alpha=1 and 2 under a strict review ceiling."""
    m = len(errors)
    best = [(1000*(m+1), -1)]*2
    # The only relevant prices are zero and prices of observed errors.
    i = 0
    w = 0
    while True:
        r = ceiling(w, scale)
        while i < m and errors[i] <= r:
            i += 1
        base = w*(m+1)
        penalty = 10000*(m-i+1)
        if base + penalty < best[0][0]:
            best[0] = (base + penalty, r)
        if base + 2*penalty < best[1][0]:
            best[1] = (base + 2*penalty, r)
        if i == m or errors[i] >= scale:
            break
        w = price(errors[i], scale)
    return [r if r >= 0 else None for _,r in best]


def charge(r, s, err):
    return 1000 if r is None else price(r, s) + 10000*(err > r)


class Ledger:
    def __init__(self, k):
        self.k = k
        self.n = self.err = self.review = self.width = self.forced = 0
        self.pending = self.hold = self.peak = self.cost = 0

    def audit(self):
        assert self.n >= 10*self.err + 9*self.pending
        assert self.n - self.review + 10*self.k >= 10*self.err + 9*self.pending
        assert 1050*self.n >= self.cost + self.hold
        assert self.pending >= 0 and self.hold >= 0

    def reserve(self, r, s):
        if r is None:
            return None, False
        need = 8950+price(r, s)
        cap = min(self.n, self.n-self.review+10*self.k)
        if (r >= s or self.cost+self.hold+need > 1050*self.n
                or 10*self.err+9*(self.pending+1) > cap):
            return None, True
        self.pending += 1
        self.hold += need
        self.audit()
        return r, False

    def resolve(self, order, s, error, in_horizon=True):
        r, blocked = order
        self.forced += blocked and in_horizon
        if r is not None:
            self.hold -= 8950+price(r,s)
            self.pending -= 1
        if error is not None:
            self.n += 1
            self.review += r is None
            if r is not None:
                self.err += error > r
                self.width += price(r,s)
            self.cost += charge(r,s,error)
            self.peak = max(self.peak, 10*self.err-self.n+self.review)
        self.audit()


class Panel:
    def __init__(self,h,d):
        self.h = h
        self.d = d
        self.past = {}
        self.last = None
        self.faded = [0.]*6
        self.acc = [0]*6
        self.point = self.ref = self.pledge = 0
        self.exp = deque(maxlen=96)
        self.persistence = deque(maxlen=96)
        self.bills = deque(maxlen=96)
        self.wait = {}
        self.ledgers = {(k,j):Ledger(k) for k in (0,1,3,10)
                        for j in range(1 if k == 0 else len(METHODS))}

    def resolve(self, u, y, in_horizon=True):
        if y is not None:
            if self.last is None:
                self.fast = y
            else:
                dt = u-self.last
                self.fast = (2*self.fast+dt*y)//(2+dt)
            self.past[u] = y
            self.last = u
        if u not in self.wait:
            return
        bases,a,b,s,opts,orders = self.wait.pop(u)
        self.pledge -= abs(a-b)
        err = None
        if y is not None:
            self.ref += abs(b-y)
            err = abs(a-y)
            self.point += err
            self.exp.append(err)
            self.persistence.append(abs(bases[0]-y))
            losses = [abs(x-y) for x in bases]
            mn = min(losses)
            for i,l in enumerate(losses):
                self.acc[i] += l
                self.faded[i] = .98*self.faded[i]+(l-mn)/20000
            self.bills.append(tuple(charge(r,s,err) for r in [None,opts[3],opts[2],opts[1]]))
        assert self.point+self.pledge <= 102*self.ref//100
        for key,slip in orders.items():
            self.ledgers[key].resolve(slip,s,err,in_horizon)

    def issue(self,t):
        u = t-self.d
        target = t+self.h
        phase = target-24*((self.d+self.h+23)//24)
        assert phase <= u and self.last <= u
        x = self.past[self.last]

        def middle(indices, default):
            vals = [self.past[n] for n in indices if n in self.past]
            return int(statistics.median(vals)) if vals else default
        slow = middle(range(u-71,u+1), x)
        bases = [x, middle(range(u-5,u+1),x), slow, middle(range(phase,phase-168,-24),slow),
                 self.past.get(phase,x), self.fast]
        b = bases[self.acc.index(min(self.acc))]
        mn = min(self.faded)
        weight = [math.exp(-32*(v-mn)) for v in self.faded]
        total = sum(weight)
        weight = [(1-1/128)*v/total+(1/128)/6 for v in weight]
        avg = round(sum(v*w for v,w in zip(bases,weight))/sum(weight))
        wanted = (4*avg+b+2)//5
        slack = 102*self.ref//100-self.point-self.pledge
        a = min(max(wanted,b-slack),b+slack)
        self.pledge += abs(a-b)
        assert self.point+self.pledge <= 102*self.ref//100

        n = len(self.exp)
        if n:
            s = max(1,2*sorted(self.persistence)[(95*n-1)//100])
            errors = sorted(self.exp)
            r = errors[-1]
            free = ceiling(price(r,s),s) if r < s else None
            unit,double = search(errors,s)
            winner = min(range(4), key=[sum(c) for c in zip(*self.bills)].__getitem__)
            pick = [None,double,unit,free][winner]
            opts = [r,free,unit,double,pick]
        else:
            s = 1
            opts = [None]*len(METHODS)
        orders = {key:ledger.reserve(opts[key[1]],s) for key,ledger in self.ledgers.items()}
        self.wait[target] = bases,a,b,s,opts,orders

    def finish(self):
        # No observation will come for trailing speculative issues. Release only.
        for u in sorted(self.wait):
            self.resolve(u,None,False)
        assert not self.wait and not self.pledge
        for (k,j),v in self.ledgers.items():
            assert not v.pending and not v.hold
            assert v.cost == 1000*v.review+v.width+10000*v.err
            stopped = int(v.n-v.review+10*k-10*v.err < 9)
            yield [self.h,self.d,k,METHODS[j],v.n,v.err,0,v.review,v.forced,v.width,
                   v.cost,self.ref,self.point,v.peak,stopped]


def clock(data,h,d):
    # Only the external stream generator knows the final clock time.
    state = Panel(h,d)
    for t in range(max(data)+d+1):
        state.resolve(t-d,data.get(t-d))
        if t >= 77:
            state.issue(t)
    return list(state.finish())


def main():
    verify_files(ROOT,'protocol.sha256')
    verify_files(SOURCE,'inputs.sha256')
    with (SOURCE/'selective.csv').open() as f:
        base = iter(list(csv.reader(f))[1:])
    rows = []
    for tag in TAGS:
        tables = json.loads((SOURCE/(tag+'.json')).read_text())
        for i,(_,data) in enumerate(sorted(tables.items())):
            for h,d in itertools.product((1,6,24),(0,6)):
                for r in clock(dict(data),h,d):
                    row = [tag,i]+r
                    if r[3] == 'max96':
                        prior = next(base)
                        assert prior == list(map(str,row[:5]+row[6:])), (prior,row)
                    rows.append(row)
        print(tag,len(rows),flush=True)
    assert len(rows)==420*16 and not list(base)
    with (ROOT/'results.csv').open('w') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(HEAD)
        w.writerows(rows)


if __name__ == '__main__':
    main()
