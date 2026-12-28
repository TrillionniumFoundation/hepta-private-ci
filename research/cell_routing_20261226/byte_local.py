"""Causal byte-frequency expert. One state per request, without cross-request storage."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import accumulate
from math import fsum,log2
from random import Random

from byte_cell import STOP,contexts,events
from byte_mix import FIRST,INITIAL,allowed,step
from massive_panel import digest,require,tidy

START=(1/16,1/16,3/4,1/8)
WIDTHS=(128,30,16,5)


class Local:
    def __init__(self):
        self.leads=Counter()
        self.types=[0]*4
        self.size=0
        self.tails={}

    @staticmethod
    def category(y):
        return 0 if y<128 else 1 if y<224 else 2 if y<240 else 3

    def predict(self,legal,y):
        require(y in legal,"symbol")
        if legal==FIRST:
            if y==STOP:
                return 1./24
            j=self.category(y)
            group=(self.types[j]+.5)/(self.size+2)
            within=(self.leads[y]+8/WIDTHS[j])/(self.types[j]+8)
            return 23./24*group*within
        c=self.tails.get(legal)
        return (c[y]+64/len(legal))/(c[-1]+64) if c else 1./len(legal)

    def learn(self,legal,y):
        require(y in legal,"symbol")
        if legal==FIRST:
            if y!=STOP:
                self.types[self.category(y)]+=1
                self.size+=1
                self.leads[y]+=1
        else:
            if legal not in self.tails:
                self.tails[legal]=Counter()
            c=self.tails[legal]
            c[y]+=1
            c[-1]+=1


def update(weights,experts):
    t=tuple(x*y for x,y in zip(weights,experts,strict=True))
    z=fsum(t)
    return z,tuple(x/z for x in t)


def score(word,head):
    memory=Local()
    weights,previous=START,INITIAL
    data={k:[] for k in ("u","z","h","a","m","p")}
    for keys,y in events(word):
        legal=allowed(keys[-1])
        base=head.values(keys,legal,y)[-3:]
        a=memory.predict(legal,y)
        m,previous=step(previous,base)
        p,weights=update(weights,(*base,a))
        memory.learn(legal,y)
        for out,x in zip(data.values(),(*base,a,m,p),strict=True):
            out.append(-log2(x))
    bits={k:fsum(x) for k,x in data.items()}
    penalties=[bits[k]-log2(prior) for k,prior in zip("uzha",START,strict=True)]
    best=min(penalties)
    total=best-log2(fsum(2.**(best-v) for v in penalties))
    gap=abs(total-bits["p"])
    require(gap<=1e-8 and bits["p"]<=min(bits["m"]+1,bits["a"]+3)+1e-8,"regret")
    return dict(symbols=len(data["u"]),bits=bits,gap=gap)


def sample(head,prior,count=512,limit=128):
    rng=Random(528028)
    seen=set(map(tidy,prior))
    words=[]
    outcomes=[]
    finished=0
    for _ in range(count):
        memory=Local()
        raw=bytearray()
        weights=START
        ended=False
        for _ in range(limit):
            keys=contexts(raw)
            legal=allowed(keys[-1])
            alphabet=sorted(legal)
            choices=[update(weights,(*head.values(keys,legal,y)[-3:],memory.predict(legal,y)))
                     for y in alphabet]
            cdf=list(accumulate(p for p,w in choices))
            require(abs(cdf[-1]-1)<1e-11,"mass")
            cdf[-1]=1.
            i=bisect_right(cdf,rng.random())
            weights=choices[i][1]
            y=alphabet[i]
            memory.learn(legal,y)
            if y==STOP:
                ended=True
                break
            raw.append(y)
        outcomes.append((ended,sha256(raw).hexdigest()))
        if ended:
            finished+=1
            word=tidy(raw.decode("utf-8",errors="strict"))
            if word:
                words.append(word)
    return dict(count=count,finished=finished,decoded=finished,nonempty=len(words),
                distinct=len(set(words)),novel=sum(w not in seen for w in words),
                distinct_novel=len(set(words)-seen),results=digest(outcomes))
