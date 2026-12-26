"""Synchronous policies. Only the simulator knows the current demand schedule."""
from collections import Counter
from random import Random

SIZE,WIDTH,EPOCHS = 48,8,8
PEERS = frozenset(range(SIZE))
MODES = ("steady","switch","diffuse")
METHODS = ("history","refresh","local","all","random","shift","informed")


def rng(seed,*labels):
    return Random("/".join(map(str,(seed,)+labels)))


def demand(seed,mode,epoch):
    if mode not in MODES or not 0<=epoch<EPOCHS:
        raise ValueError("schedule")
    ring = sorted(PEERS)
    rng(seed,"layout").shuffle(ring)
    r = rng(seed,"diffuse",epoch)
    # Map (owner, slot) to caller. Every slot is a fixed-point-free permutation.
    shift = 2 if mode=="switch" and epoch>=4 else 0
    jumps = [r.randrange(1,SIZE) if mode=="diffuse" else 1+j%2+shift for j in range(WIDTH)]
    return {(owner,j):ring[(i+step)%SIZE] for i,owner in enumerate(ring)
            for j,step in enumerate(jumps)}


def best(row):
    return frozenset(sorted((i for i,v in row.items() if v>0),key=lambda i:(-row[i],i))[:2])


def plan(seed,epoch,method,total,previous):
    if method not in METHODS[:-2]:
        raise ValueError("not a deployable policy")
    result = []
    for i in range(SIZE):
        other = PEERS-{i}
        if method=="local":
            want = frozenset()
        elif method=="random":
            want = frozenset(rng(seed,method,epoch,i).sample(sorted(other),2))
        elif method=="all" or not epoch:
            want = other
        elif method=="history":
            want = best(total[i])
        else:
            want = best(previous[i])
            want = want|{rng(seed,method,epoch,i).choice(sorted(other-want))} if want else other
        if not want<=other:
            raise ValueError("history includes unauthorized index")
        result.append(want)
    return result


def diagnostics(calls,active):
    oracle = [Counter() for _ in PEERS]
    for (owner,_),caller in calls.items():
        oracle[caller][owner] += 1
    return dict(shift=[active[(i+1)%SIZE]-{i} for i in range(SIZE)],
                informed=list(map(best,oracle)))


class Learner:
    def __init__(self):
        self.total = [Counter() for _ in PEERS]
        self.last = [Counter() for _ in PEERS]

    def ingest(self,scope,feedback):
        window = [Counter() for _ in PEERS]
        for caller,peer,bit in feedback:
            if not (caller in PEERS and peer in PEERS-{caller} and peer in scope[caller]
                    and type(bit) is bool):
                raise ValueError("not an admitted edge or not one bit")
            window[caller][peer] += 1 if bit else -1
        for total,row in zip(self.total,window,strict=True):
            total.update(row)
        self.last = window
