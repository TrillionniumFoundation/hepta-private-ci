"""Integer outer bounds on coalition values; exact summation over all insertion orders."""
from collections import Counter
from fractions import Fraction as F
from math import comb
import numpy as np
from ..dominance.bounds import DEN,floor_word
from ..reproduce import require

N = 8
LAST = 2**N-1


def mass(row):
    counts = {}
    for z,q in row["payoff"].items():
        x = floor_word(z)
        require(x==z*DEN and q>0,"dyadic payoff")
        counts[x] = floor_word(q)
    rem = DEN-sum(counts.values())
    require(0<=rem<len(counts),"mass")
    c = row["calls"]
    return (counts,rem,floor_word(c),-floor_word(-c))


def point(table,total,calls):
    # 'take' works in units of 1/(20*total). Each atom supplies 20 times its integer mass.
    m = sum(v*k for k,v in table.items())
    remaining = total
    loss = 0
    for price,freq in sorted(table.items()):
        if remaining==0:
            break
        take = min(20*freq,remaining)
        loss -= price*take
        remaining -= take
    require(remaining==0 and sum(table.values())==total and min(table.values())>=0,"pool counts")
    return F(m,total*DEN),F(loss,total*DEN),F(calls,total)


class Sum:
    def __init__(self):
        self.a,self.b = Counter(),Counter()
        self.low,self.high,self.n = 0,0,0

    def update(self,m,s=1):
        data,r,x,y = m
        for price,n in data.items():
            self.a[price] += n*s
            self.b[price] += n*s
        self.a[min(data)] += s*r
        self.b[max(data)] += s*r
        self.low += s*x
        self.high += s*y
        self.n += s

    def bounds(self,base):
        size = (self.n+base.n)*DEN
        def merged(a,b):
            # Counter addition drops negative totals. Preserve them until verification.
            x = a.copy()
            x.update(b)
            return x
        m0,r1,c1 = point(merged(base.a,self.a),size,self.high+base.high)
        m1,r0,c0 = point(merged(base.b,self.b),size,self.low+base.low)
        j0,j1 = m0-r1/4-c1/100,m1-r0/4-c0/100
        box = dict(mean=(m0,m1),calls=(c0,c1),pooled_CVaR95=(r0,r1),J=(j0,j1))
        require(all(0<=b-a<=F(1,10**18) for a,b in box.values()),"bound")
        return box


class Ledger:
    def __init__(self):
        self.base = Sum()
        self.updates = [Sum() for _ in range(LAST+1)]
        self.changed = [0]*(LAST+1)
        self.rows = [[],[]]
        self.shifts = Counter()

    def apply(self,b,changes,law,summary):
        default = law[b]
        outside = mass(default)
        self.base.update(outside)
        by_plan = {v:mass(law[v]) for v in set(changes.values())}
        for key,t in changes.items():
            self.changed[key] += 1
            self.updates[key].update(outside,-1)
            self.updates[key].update(by_plan[t])
        x = law[changes.get(LAST,b)]
        for group,row in zip(self.rows,(default,x),strict=True):
            group.append(row)
        if LAST in changes:
            val = lambda r:summary.metrics(r["payoff"],r["calls"],F(1))
            before,after = val(default),val(x)
            for k in ("J","mean","calls","pooled_CVaR95"):
                self.shifts[k+"_up"] += int(after[k]>before[k])
                self.shifts[k+"_down"] += int(after[k]<before[k])

    def totals(self):
        require(all(x.n==0 for x in self.updates),"rows")
        return [x.bounds(self.base) for x in self.updates]


def sub(x,y):
    return x[0]-y[1],x[1]-y[0]


def avg(items):
    return tuple(sum(a)/len(items) for a in zip(*items,strict=True))


def direction(v):
    return 1 if v[0]>0 else -1 if v[1]<0 else 0


def summarize(values):
    out = Counter({1:0,-1:0,0:0})
    out.update(direction(x) for x in values)
    return dict(gain=out[1],loss=out[-1],unresolved=out[0],worst_lower=float(min(v[0] for v in values)),
                best_upper=float(max(v[1] for v in values)),average=float(avg(values)[0]))


def attribution(v,proxy):
    require(len(v)==len(proxy)==LAST+1,"all subsets")
    groups = [[k for k in range(LAST+1) if k.bit_count()==j] for j in range(N+1)]
    levels,edges,proxy_edges,participants = [],[],[],[]
    for j,keys in enumerate(groups):
        require(len(keys)==comb(N,j),"subset count")
        group = [v[k] for k in keys]
        row = dict(size=j,subsets=len(group),mean=float(avg(group)[0]),
                   worst=float(min(t[0] for t in group)),best=float(max(t[1] for t in group)))
        if j<N:
            new,raw = [],[]
            for k in keys:
                for i in range(N):
                    u = k|(1<<i)
                    if k!=u:
                        new.append(sub(v[u],v[k]))
                        raw.append(proxy[u]-proxy[k])
            edges.extend(new)
            proxy_edges.extend(raw)
            row["marginals"] = summarize(new)
            next_avg = sub(avg([v[k] for k in groups[j+1]]),avg(group))
            require(avg(new)==next_avg,"level efficiency")
        levels.append(row)
    total = [F(0),F(0)]
    for i in range(N):
        flag = 1<<i
        phi = avg([avg([sub(v[k+flag],v[k]) for k in group if not (k&flag)])
                   for group in groups[:-1]])
        for j in (0,1):
            total[j] += phi[j]
        drop = sub(v[LAST],v[LAST-flag])
        participants.append(dict(index=i,shapley=float(phi[0]),shapley_sign=direction(phi),
             delete_loss=float(drop[0]),delete_sign=direction(drop),width=float(phi[1]-phi[0])))
    diff = sub(v[LAST],v[0])
    require(total[0]<=diff[0]<=diff[1]<=total[1],"Shapley efficiency")
    votes = Counter()
    for e,p in zip(edges,proxy_edges,strict=True):
        sign = direction(e)
        votes["unresolved" if not sign or p==0 else "agree" if p*sign>0 else "disagree"] += 1
    # Proxy computed in binary64, correlation and relative ordering are descriptive only.
    from scipy.stats import spearmanr
    rho = spearmanr(proxy_edges,[float((a+b)/2) for a,b in edges]).statistic
    return dict(levels=levels,marginals=summarize(edges),players=participants,efficiency_verified=True,
                sum_phi_width=float(total[1]-total[0]),proxy_agreement=votes,
                proxy_spearman=float(rho) if np.isfinite(rho) else None)
