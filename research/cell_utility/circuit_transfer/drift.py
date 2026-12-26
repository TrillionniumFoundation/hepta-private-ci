"""Monitor a frozen read policy via delayed terminal bits. No retraining, no restart."""
from fractions import Fraction as F
import json
from math import log,ceil,sqrt

import numpy as np

import calibrate as c
import calibrate_run as fit
import deadline as d

B = F(3624,4096)
P = F(3636,4096)
TARGETS = (F(88,100),F(84,100),F(60,100))
T = 128
SIZE = 4096
RUNS = 2048
UNIT = 1<<40
BASE = 20261226250


def factor(x):
    """Exact floor of 2^40 log of a positive rational, via directed intervals."""
    a,b = c.log_bounds(x.numerator)
    u,v = c.log_bounds(x.denominator)
    low,high = (a-v)*UNIT//c.UNIT,(b-u)*UNIT//c.UNIT
    c.check(low==high,"uncertain round")
    return low


def constants():
    rows = [(factor(q/B),factor((1-q)/(1-B))) for q in TARGETS]
    c.check(max(abs(a) for pair in rows for a in pair)*SIZE*T<1<<62,"overflow")
    return rows,{k:factor(F(k))+1 for k in (60,60*T)}


def pricing():
    n,counts = fit.population()
    read = covered = 0
    gain = slope = F()
    for (u,f),mult in counts.items():
        g,l = d.lower(u,3624,f)
        if g>0:
            read += mult
            covered += mult*(20-f)
            gain += mult*g
            slope += mult*l
    mass = F(covered,20*n)
    c.check(F(read,n)-mass*min(TARGETS)<F(1,20) and 1-mass>F(1,20),"common tail")
    return F(read,n),mass,gain/n,slope/n


def scenarios():
    return [(B,T,None),(P,T,None)]+[(P,k,q) for q in TARGETS for k in (0,64,112)]


def sample(seed,mass,start,k,q):
    rng = np.random.Generator(np.random.PCG64(seed))
    n = rng.binomial(SIZE,float(mass),size=(RUNS,T))
    rates = np.full(T,float(start))
    if q is not None:
        rates[k:] = float(q)
    x = rng.binomial(n,rates)
    return n,x


def alarms(n,x,scan):
    c.check(n.shape==x.shape and n.ndim==2 and n.shape[1]==T and
            n.dtype==x.dtype==np.int64 and np.all((0<=x)&(x<=n)&(n<=SIZE)),"batch counters")
    rows,threshold = constants()
    limit = threshold[60*T if scan else 60]
    gain = np.zeros((n.shape[0],len(rows)),dtype=np.int64)
    out = np.full(n.shape[0],T+1,dtype=np.int64)
    good,bad = np.array(rows,dtype=np.int64).T
    for j in range(T):
        right = x[:,j:j+1]
        wrong = n[:,j:j+1]-right
        if scan:
            gain = np.maximum(0,gain)
        gain += right*good+wrong*bad
        hit = np.any(gain>=limit,axis=1)
        out[(out>T)&hit] = j+1
    return out


def price(times,k,g0,g1,delay):
    # Stopping decisions at the beginning of a batch only use past labels.
    active = np.minimum(T,times+delay)
    first = np.minimum(k,active)
    rest = active-first
    value = (first*float(g0)+rest*float(g1))/T
    return dict(before=int((times<=k).sum()),no_alarm=int((times>T).sum()),
                effective=int((active<T).sum()),active_batches=int(active.sum()),
                post_batches=int(rest.sum()),post_requests=float(SIZE*rest.mean()),
                net=float(value.mean()),se=float(value.std(ddof=1)/sqrt(len(value))))


def detectability(q,mass):
    # If probability of any alert by a deadline is at least 95% under q,
    # the induced binary KL must exceed kl(.95 || .05).
    def kl(x,y):
        return float(x)*log(float(x/y))+float(1-x)*log(float((1-x)/(1-y)))
    data = kl(q,B)
    bound = kl(F(19,20),F(1,20))
    requests = ceil(bound/(float(mass)*data))
    return dict(kl_per_label=data,min_requests=requests,min_batches=ceil(requests/SIZE))


def run():
    read,mass,g,s = pricing()
    gain = lambda p:g+s*(p-B)
    rows,limits = constants()
    report = []
    for i,(start,k,q) in enumerate(scenarios()):
        n,x = sample(BASE+i,mass,start,k,q)
        old = gain(start)
        new = gain(q if q is not None else start)
        records = dict(always=float((k*old+(T-k)*new)/T),never=0)
        for tag,scan in (("first",False),("scan",True)):
            times = alarms(n,x,scan)
            records[tag] = [price(times,k,old,new,delay) for delay in (0,3)]
        report.append(dict(seed=BASE+i,base=str(start),stable=k,change=str(q) if q else None,
                           net_after=float(new),comparison=records))
    return dict(b=str(B),service=dict(rate=str(read),label=str(mass),gain=str(g),slope=str(s),
                break_even=str(B-g/s)),runs=RUNS,horizon=T,block=SIZE,delays=[0,3],factors=rows,
                thresholds=limits,information={str(q):detectability(q,mass) for q in TARGETS},
                simulation=report,production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":")))
