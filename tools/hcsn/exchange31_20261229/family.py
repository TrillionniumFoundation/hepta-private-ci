"""Causal 10-minute source adapter. Read paired raw observations only after durable issue."""
from collections import deque
from datetime import datetime
from hashlib import sha256
from math import exp, fsum, isfinite, sqrt, sumprod
import os
from pathlib import Path

from linear import H, check, clip, mean, solve, squash
from source import S, T, bound, dump, sha

TRIALS = 156
LAGS = (0,1,2,3,143,144,1007,1008)


class Tape:
    def __init__(self,path,meta):
        header,*self.rows = bound(path,meta).splitlines()
        check(header==b"timestamp,value" and len(self.rows)==meta["rows"],"tape")
        self.clock = None
        self.count = self.step = 0
        self.prefix = sha256()
        self.chain = sha256()
        self.past = deque(maxlen=T)
        self.consume(T)

    def consume(self,n):
        check(self.count+n<=T+S*self.step and 2*(self.count+n)<=len(self.rows),"ahead")
        values = []
        for _ in range(n):
            pair = []
            for row in self.rows[2*self.count:2*self.count+2]:
                ts,raw = row.decode("ascii").split(",")
                t = datetime.fromisoformat(ts)
                check(self.clock is None or (t-self.clock).total_seconds()==300,"raw clock")
                self.clock = t
                self.prefix.update(row+b"\n")
                pair.append(float(raw))
            v = mean(pair)
            check(isfinite(v),"missing")
            self.past.append(v)
            self.count += 1
            values.append(v)
        return values

    def observe(self,j):
        check(self.step==j and self.count==T+j*S and 0<=j<TRIALS, "origin")
        return list(self.past)

    def settle(self,j,record,out):
        check(self.step==j and self.count==T+j*S and j<TRIALS, "early outcome")
        payload = dump([j,self.count,self.prefix.hexdigest(),self.chain.hexdigest(),record])
        check(out.write(payload)==len(payload), "write")
        out.flush()
        os.fsync(out.fileno())
        self.chain.update(sha256(payload).digest())
        self.step += 1
        values = self.consume(S if self.step<TRIALS else max(H))
        return [values[h-1] for h in H]

    def close(self,path):
        chain = sha256()
        with path.open("rb") as f:
            for _ in range(TRIALS):
                row = f.readline()
                check(row.endswith(b"\n"), "issue framing")
                chain.update(sha256(row).digest())
            check(not f.read(1),"extra issue records")
        check(self.step==TRIALS and self.chain.digest()==chain.digest() and
              self.count==T+(TRIALS-1)*S+max(H),"tail")
        return dict(origins=TRIALS, clock_rows=self.count, raw_rows=2*self.count,
                    remaining_raw=len(self.rows)-2*self.count, chain=chain.hexdigest(),
                    prefix=self.prefix.hexdigest(), sealed_bytes=path.stat().st_size)


def experts(x):
    mu = mean(x)
    scale = sqrt(fsum((t-mu)**2 for t in x)/T+1e-8)
    z = [(v-mu)/scale for v in x]
    short = mean(x[-144:])
    # Each matching endpoint i must have its outcome at i+h within the visible prefix.
    weight = [(1/32+fsum((z[i-k]-z[-1-k])**2 for k in range(12))/12)**-3
              for i in range(11,T)]
    out = []
    for h in H:
        week = mean([x[-1+h-1008*j] for j in range(1,5)])
        a = exp(-h/4)
        targets = [x[i+h]+a*(x[-1]-x[i]) for i in range(11,T-h)]
        own = sumprod(targets,weight[:-h])/fsum(weight[:-h])
        lagged = [z[1008-l:T-h-l] for l in LAGS]
        gram = [[sumprod(v,w)+12*(i==j) for j,w in enumerate(lagged)] for i,v in enumerate(lagged)]
        coef = solve(gram,[sumprod(v,z[1008+h:]) for v in lagged])
        ar = mu+scale*sumprod(coef,[z[-1-l] for l in LAGS])
        # With no additional sensors, the shared and single-channel estimates coincide.
        raw = [x[-1],short,x[h-145],x[h-1009],week,week+short-mu,own,own,ar,ar]
        out.append([clip(squash(v,mu,scale)) for v in raw])
    return mu,scale,out


def augment(x,losses):
    if not losses:
        return x+[mean(x)]*2
    v = [mean(c) for c in zip(*losses,strict=True)]
    r = [exp(-32*(t-min(v))) for t in v]
    return x+[x[v.index(min(v))],sumprod(r,x)/fsum(r)]


class Context:
    """Each M has its own historical side inputs. The exchanged I cannot affect those."""
    def __init__(self):
        self.ema = [0.]*8
        self.err = 0.

    def observe(self,x,base):
        newer = [min(1.,max(-1.,2*z)) for z in (x[0]-.5,x[3]-base,x[7]-base,self.err)]
        for i,v in enumerate(newer):
            self.ema[i] += .5*(v-self.ema[i])
            self.ema[4+i] += .125*(v-self.ema[4+i])
        return self.ema[:]
