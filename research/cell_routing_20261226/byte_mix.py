"""A prefix-only UTF-8 filter and predictive likelihood mixture on fixed byte cells."""
from bisect import bisect_right
from hashlib import sha256
from itertools import accumulate
from math import fsum,log2
from random import Random

from byte_cell import ALPHABET,STOP,TOTAL,contexts,events
from massive_panel import digest,require,tidy

INITIAL=(.125,.125,.75)
EPS=1./128
FIRST=frozenset((*range(128),*range(194,245),STOP))
CONT=frozenset(range(128,192))
NARROW={224:frozenset(range(160,192)),237:frozenset(range(128,160)),
        240:frozenset(range(144,192)),244:frozenset(range(128,144))}


def allowed(prefix):
    """Legal next bytes after a reachable, possibly incomplete UTF-8 prefix."""
    if not prefix:
        return FIRST
    seen=0
    for b in reversed(prefix[-4:]):
        if 128<=b<=191:
            seen+=1
            continue
        needed=0 if b<128 else 1 if 194<=b<224 else 2 if 224<=b<240 else 3 if 240<=b<=244 else -1
        require(0<=seen<=needed,"invalid prefix")
        if seen==needed:
            return FIRST
        return CONT if seen else NARROW.get(b,CONT)
    raise ValueError("missing lead byte")


class Head:
    def __init__(self,table):
        self.table=table
        self.mass={}

    def values(self,keys,valid,y):
        """Raw full, masked full, uniform, safe zero order and safe full."""
        require(y in valid,"symbol")
        u=1./len(valid)
        p=1./len(ALPHABET)
        norm=len(valid)/len(ALPHABET)
        zero=u
        for k in keys:
            row=self.table.get(k)
            if row is None:
                break
            tag=(k,valid)
            if tag not in self.mass:
                self.mass[tag]=sum(c for a,c in row.items() if a in valid)
            den=row[TOTAL]+8
            p=(row.get(y,0)+8*p)/den
            norm=(self.mass[tag]+8*norm)/den
            if not k:
                zero=p/norm
        masked=p/norm
        return p,masked,u,(1.-EPS)*zero+EPS*u,(1.-EPS)*masked+EPS*u


def step(weights,experts):
    products=tuple(w*x for w,x in zip(weights,experts,strict=True))
    den=(products[0]+products[1])+products[2]
    return den,tuple(p/den for p in products)


def evaluate(word,head,router=None,observe=None):
    weights=INITIAL
    scores={k:[] for k in ("raw","mask","u","z","h","mix")}
    for keys,y in events(word):
        valid=allowed(keys[-1])
        chosen=head if router is None else router(keys)
        values=chosen.values(keys,valid,y)
        p,following=step(weights,values[-3:])
        if observe is not None:
            observe(weights,values[-3:],p,following)
        for dest,x in zip(scores.values(),(*values,p),strict=True):
            dest.append(-log2(x))
        weights=following
    length=len(scores["raw"])
    bits={k:fsum(v) for k,v in scores.items()}
    # Independent log-space marginal over the entire string.
    totals=[bits[k]-log2(w) for k,w in zip(("u","z","h"),INITIAL,strict=True)]
    best=min(totals)
    marginal=best-log2(fsum(2.**(best-t) for t in totals))
    gap=abs(bits["mix"]-marginal)
    require(gap<=1.e-8 and bits["mix"]<=best+1.e-8,"string likelihood")
    require(bits["mix"]<=bits["raw"]+log2(4/3)-length*log2(1.-EPS)+1.e-8,"regret")
    return dict(symbols=length,bits=bits,gap=gap)


def generate(head,prior,count=512,limit=128):
    rng=Random(528028)
    seen=set(map(tidy,prior))
    words=[]
    outcomes=[]
    lengths=[]
    finished=0
    for _ in range(count):
        raw=bytearray()
        weights=INITIAL
        ended=False
        for _ in range(limit):
            keys=contexts(raw)
            valid=allowed(keys[-1])
            symbols=sorted(valid)
            probs=[step(weights,head.values(keys,valid,y)[-3:]) for y in symbols]
            cdf=list(accumulate(p for p,_ in probs))
            require(abs(cdf[-1]-1.)<1.e-11,"predictive mass")
            cdf[-1]=1.
            i=bisect_right(cdf,rng.random())
            weights=probs[i][1]
            if symbols[i]==STOP:
                ended=True
                break
            raw.append(symbols[i])
        lengths.append(len(raw))
        outcomes.append((ended,sha256(raw).hexdigest()))
        if ended:
            finished+=1
            text=tidy(raw.decode("utf-8",errors="strict"))
            if text:
                words.append(text)
    return dict(count=count,finished=finished,decoded=finished,nonempty=len(words),
                distinct=len(set(words)),novel=sum(w not in seen for w in words),
                distinct_novel=len(set(words)-seen),mean_bytes=fsum(lengths)/count,
                longest=max(lengths),results=digest(outcomes))
