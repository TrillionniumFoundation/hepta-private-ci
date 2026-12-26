"""Adaptive rank order with full feedback from a confirmed position. No identity in the state."""
from hashlib import sha256
from itertools import permutations,product
import json
from math import log
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from sense_prepare import HERE,check,digest,dump,pin

PLAN = "99973309f373c3c820c297f3a978453a712abfb3ed4f67f1c9f33893661fb7fa"
LOCK = "8eed606f4b0249904d67cce7274d2fc6401746965b6bdce09a7568c2b9d0088f"
Q = 1<<20
RADIX = 256*Q
BAD = (1<<64)-1
STATIC = tuple(permutations(range(3)))
N = 8
RATE = log(16/15)
ENVIRONMENTS = ("original","cycles","shuffle")


def fixed(kind,t):
    return int.from_bytes(sha256(f"hepta-order-{kind}-v1|{t}".encode()).digest(),"big")


def layout(env,t):
    if env=="original":
        return STATIC[0]
    if env=="cycles":
        return tuple((j+t//48)%3 for j in range(3))
    check(env=="shuffle","order generator")
    return STATIC[fixed("shuffle",t)%6]


class Native:
    def __init__(self,folder):
        check(digest(HERE/"ORDER_PLAN.md")==PLAN,"design")
        self.fds = []
        try:
            ops = mapped(folder,LOCK,"slot",self.fds)
            self.decay = ops["slot_decay"]
            self.share = ops["slot_share"]
            self.draw = ops["slot_draw"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def choose(api,weights,ticket):
    check(sum(weights)==Q and len(weights)==N and min(weights)>=256 and 0<=ticket<Q,"simplex")
    prefix = 0
    selected = []
    for i,w in enumerate(weights):
        v = api.draw(prefix,w,ticket)
        check(v==int(prefix<=ticket<prefix+w),"draw")
        if v:
            selected.append(i)
        prefix += w
    check(len(selected)==1,"unique draw")
    return selected[0]


def learn(api,weights,loss):
    u = [api.decay(p,l) for p,l in zip(weights,loss,strict=True)]
    check(u==[p*(16**(2-l))*(15**l) for p,l in zip(weights,loss,strict=True)],"decay")
    mass = sum(u)
    check(225*Q<=mass<=RADIX,"mass")
    parts = [divmod(api.share(n,mass),RADIX) for n in u]
    check(all((x-256)*mass+r==(Q-Q//512)*n and 0<=r<mass
              for (x,r),n in zip(parts,u,strict=True)),"quotient")
    left = Q-sum(v[0] for v in parts)
    check(0<=left<N,"rounding balance")
    priority = sorted(range(N),key=lambda i:(-parts[i][1],i))
    allocated = [x[0]+int(i in priority[:left]) for i,x in enumerate(parts)]
    check(sum(allocated)==Q and min(allocated)>=256,"weight floor")
    check(all(abs(w*mass-(256*mass+(Q-Q//512)*n))<mass for w,n in zip(allocated,u,strict=True)),
          "share error")
    return allocated


def bound(n,switches,minimum):
    check(n>=1 and 0<=switches<n and 0<minimum<=Q//N,"comparator")
    return (log(Q/minimum)+(n-1-switches)*log(512/511)+switches*log(Q/256))/RATE+n*RATE/2


class Stream:
    def __init__(self,api):
        self.api = api
        self.weights = [Q//N]*N
        self.recency = list(range(3))
        self.counts = [0]*3
        self.follow = [[0]*3 for _ in range(3)]
        self.last = None
        self.pending = None
        self.position = 0

    def propose(self):
        check(self.pending is None,"unconfirmed call")
        row = self.follow[self.last] if self.last is not None else [0]*3
        markov = tuple(sorted(range(3),key=lambda i:(-row[i],-self.counts[i],i)))
        experts = STATIC+(tuple(self.recency),markov)
        picked = choose(self.api,self.weights,fixed("draw",self.position)%Q)
        self.pending = experts,picked
        return experts[picked]

    def finish(self,position):
        check(self.pending is not None and position in (0,1,2),"confirmed position required")
        experts,chosen = self.pending
        loss = [z.index(position) for z in experts]
        original = self.weights
        self.weights = learn(self.api,original,loss)
        self.recency.remove(position)
        self.recency.insert(0,position)
        self.counts[position] += 1
        if self.last is not None:
            self.follow[self.last][position] += 1
        self.last = position
        self.position += 1
        self.pending = None
        return loss,original,chosen


def exercise(folder):
    api = Native(folder)
    try:
        u = [api.share(0,0),api.share(3,2),api.share(6,RADIX+1),api.decay(Q+1,0),api.decay(1,3),
             api.draw(Q,1,0),api.draw(0,0,Q),api.draw(Q+1,0,0),api.draw(0,Q+1,0)]
        check(all(v==BAD for v in u),"invalid")
        for x in (0,1,256,128000,Q-1,Q):
            for y in (0,1,2):
                check(api.decay(x,y)==x*(256,240,225)[y],"decay boundary")
        for m in (1,2,257,225*Q,RADIX-1,RADIX):
            for x in (0,1,m//2,m-1,m):
                a,b = divmod((Q-Q//512)*x,m)
                check(api.share(x,m)==(256+a)*RADIX+b,"share boundary")
        weights = [Q//8]*N
        outputs = []
        for pattern in product(range(3),repeat=N):
            weights = learn(api,weights,pattern)
            outputs.append(weights)
        n = 0
        for w in outputs[::17]:
            previous = 0
            for i,size in enumerate(w):
                for ticket in (previous,previous+size-1):
                    check(choose(api,w,ticket)==i,"interval")
                    n += 1
                previous += size
        count = 0
        for digits in product(range(3),repeat=5):
            state = Stream(api)
            for d in digits:
                state.propose()
                state.finish(d)
            check(sum(state.counts)==5 and sum(map(sum,state.follow))==4,"history")
            count += 1
        return dict(plan=PLAN,states=count,draws=n,rejected=len(u),patterns=len(outputs),
                    code={k:digest(HERE/k) for k in ("slot_model.py","slot_cells.hepta","slot_kernel.json")},
                    updated=pin(dump(outputs)))
    finally:
        api.close()


if __name__=="__main__":
    print(json.dumps(exercise(Path(sys.argv[1])),indent=2,sort_keys=True))
