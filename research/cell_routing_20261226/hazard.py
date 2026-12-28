"""Cross-cell sufficient statistics for predicting only the next UTF-8 boundary decision."""
from bisect import bisect_right
from hashlib import sha256
from itertools import accumulate
from math import exp,expm1,fsum,log2
from random import Random
from unicodedata import category

from byte_cell import STOP,events
from byte_local import Local,update
from byte_mix import FIRST,allowed
from massive_panel import digest,require,tidy

PRIORS=(.25,.375,.375)
BASE=1/24
LENGTH=2*16*4*2
EMPTY=(0,)*LENGTH


def previous(c):
    return 0 if not c else 1 if c.isspace() else 2 if category(c).startswith("P") else 3


def boundaries(word):
    age=octets=kind=0
    for c in word:
        yield age,octets,kind,0
        age+=1
        octets+=len(c.encode())
        kind=previous(c)
    yield age,octets,kind,1


def offsets(age,octets,kind):
    return 8*min(age//4,15)+2*kind,128+8*min(octets//4,15)+2*kind


def train(words):
    tab=list(EMPTY)
    for word in words:
        for age,octets,kind,stop in boundaries(word):
            for i in offsets(age,octets,kind):
                tab[i]+=1
                tab[i+1]+=stop
    return tuple(tab)


def valid(state):
    require(len(state)==LENGTH and all(type(x) is int for x in state)
            and all(0<=state[i+1]<=state[i] for i in range(0,LENGTH,2)),"counters")
    for j in (0,1):
        require(sum(state[j:128:2])==sum(state[128+j::2]),"unbalanced clocks")
    return state


def combine(parts):
    return valid(tuple(map(sum,zip(EMPTY,*map(valid,parts),strict=True))))


def remove(total,delta):
    return valid(tuple(a-b for a,b in zip(valid(total),valid(delta),strict=True)))


def readout(state):
    table=[]
    valid(state)
    for i in range(0,LENGTH,8):
        g=(sum(state[i+1:i+8:2])+1)/(sum(state[i:i+8:2])+24)
        for j in range(i,i+8,2):
            table.append((state[j+1]+16*g)/(state[j]+16))
    return table


def channels(head,age,octets,kind,stop):
    z=BASE if stop else 1.-BASE
    raw=[head[i//2] for i in offsets(age,octets,kind)]
    fixed=[-(2*t+1)/720 for t in (age,octets)]
    if stop:
        return (z,*raw),(z,*(-expm1(x) for x in fixed))
    return (z,*(1.-p for p in raw)),(z,*(exp(x) for x in fixed))


def whole(bits):
    losses=[fsum(b)-log2(p) for p,b in zip(PRIORS,bits,strict=True)]
    best=min(losses)
    return best-log2(fsum(2.**(best-v) for v in losses))


def content(word):
    memory=Local()
    costs=[]
    for keys,y in events(word):
        legal=allowed(keys[-1])
        prob=memory.predict(legal,y)
        costs.append(-log2(prob))
        memory.learn(legal,y)
    return fsum(costs)


def score(word,head,base):
    ws=[PRIORS,PRIORS]
    costs=[[],[]]
    parts=[[[] for _ in range(3)] for _ in range(2)]
    for event in boundaries(word):
        for j,likelihoods in enumerate(channels(head,*event)):
            p,ws[j]=update(ws[j],likelihoods)
            costs[j].append(-log2(p))
            for steps,prob in zip(parts[j],likelihoods,strict=True):
                steps.append(-log2(prob))
    a=fsum(parts[0][0])
    l,q=map(fsum,costs)
    gap=max(abs(l-whole(parts[0])),abs(q-whole(parts[1])))
    require(gap<=1e-8 and max(l,q)<=a+2+1e-8,"likelihood bound")
    return dict(symbols=1+len(word.encode()),bits=dict(a=base,l=base+(l-a),q=base+(q-a)),
                gap=gap,hazard=(a,l,q))


def draw(head,prior,count=512,limit=128):
    rng=Random(528128)
    seen=set(map(tidy,prior))
    traces=[]
    words=[]
    for _ in range(count):
        raw=bytearray()
        memory=Local()
        age=kind=0
        w=PRIORS
        done=False
        for _ in range(limit):
            legal=allowed(raw)
            symbols=sorted(legal)
            if legal==FIRST:
                z,next_z=update(w,channels(head,age,len(raw),kind,1)[0])
                c,next_c=update(w,channels(head,age,len(raw),kind,0)[0])
                probabilities=[z if y==STOP else c*memory.predict(legal,y)/(1.-BASE)
                               for y in symbols]
            else:
                probabilities=[memory.predict(legal,y) for y in symbols]
            cdf=list(accumulate(probabilities))
            require(abs(cdf[-1]-1.)<1e-11,"mass")
            cdf[-1]=1.
            y=symbols[bisect_right(cdf,rng.random())]
            if y==STOP:
                done=True
                break
            if legal==FIRST:
                w=next_c
                start=len(raw)
            memory.learn(legal,y)
            raw.append(y)
            if allowed(raw)==FIRST:
                age+=1
                kind=previous(raw[start:].decode("utf-8",errors="strict"))
        traces.append((done,sha256(raw).hexdigest()))
        if done:
            s=tidy(raw.decode("utf-8",errors="strict"))
            if s:
                words.append(s)
    return dict(count=count,decoded=sum(t[0] for t in traces),nonempty=len(words),
                distinct=len(set(words)),distinct_novel=len(set(words)-seen),digest=digest(traces))
