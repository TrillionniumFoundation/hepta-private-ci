"""Variable-order count readout with reversible cell contributions, over raw public bytes."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
from itertools import accumulate,combinations
from math import fsum,log2
from random import Random

from massive_panel import digest,require,tidy

MAXIMUM=6
STOP=256
TOTAL=-1
ALPHABET=range(STOP+1)
PAIRS=tuple(combinations(range(4),2))


def contexts(prefix):
    width=min(len(prefix),MAXIMUM)
    return [b""]+[bytes(prefix[-k:]) for k in range(1,width+1)]


def events(word):
    raw=word.encode("utf-8")
    for j,symbol in enumerate((*raw,STOP)):
        yield contexts(raw[max(0,j-MAXIMUM):j]),symbol


def train(words):
    result={}
    for word in words:
        for keys,y in events(word):
            for k in keys:
                if k not in result:
                    result[k]=Counter()
                r=result[k]
                r[TOTAL]+=1
                r[y]+=1
    return result


def merge(components):
    out={}
    for table in components:
        for k,row in table.items():
            if k in out:
                out[k].update(row)
            else:
                out[k]=row.copy()
    return out


def remove(all_rows,part):
    out={k:r.copy() for k,r in all_rows.items()}
    for k,row in part.items():
        require(k in out,"missing context")
        active=out[k]
        for y,v in row.items():
            require(v>0 and active[y]>=v,"underflow")
            active[y]-=v
            if not active[y]:
                del active[y]
        if not active:
            del out[k]
        else:
            require(active[TOTAL]>0 and active.total()==2*active[TOTAL],"unbalanced")
    return out


def wire(table):
    h=sha256()
    size=entries=0
    for k,row in sorted(table.items()):
        require(len(k)<=MAXIMUM and row[TOTAL]>0 and row.total()==2*row[TOTAL],"total")
        for y,n in sorted(row.items()):
            if y==TOTAL:
                continue
            require(y in ALPHABET and type(n) is int and 0<n<2**32,"counter")
            raw=bytes([len(k)])+k+y.to_bytes(2,"little")+n.to_bytes(4,"little")
            h.update(raw)
            size+=len(raw)
            entries+=1
    return dict(contexts=len(table),entries=entries,bytes=size,sha256=h.hexdigest())


def prob(table,keys,symbol):
    p=1./len(ALPHABET)
    for k in keys:
        row=table.get(k)
        if row is None:
            break
        p=(row.get(symbol,0)+8*p)/(row[TOTAL]+8)
    return p


def choose(cells,keys):
    order=[]
    for index,cell in enumerate(cells):
        for key in reversed(keys):
            if key in cell:
                order.append((-len(key),-cell[key][TOTAL],index))
                break
        else:
            order.append((0,0,index))
    return tuple(sorted(t[-1] for t in sorted(order)[:2]))


def score(table,word):
    return fsum(-log2(prob(table,keys,y)) for keys,y in events(word))


def loss(word,table,cells=None,pair_tables=None,fixed=None):
    errors={"zero":[],"full":[]}
    if cells is not None:
        errors.update(fixed=[],routed=[])
    routes=Counter()
    previous=None
    switches=0
    for keys,y in events(word):
        errors["zero"].append(-log2(prob(table,keys[:1],y)))
        errors["full"].append(-log2(prob(table,keys,y)))
        if cells is not None:
            pair=choose(cells,keys)
            errors["fixed"].append(-log2(prob(pair_tables[fixed],keys,y)))
            errors["routed"].append(-log2(prob(pair_tables[pair],keys,y)))
            routes[pair]+=1
            switches+=int(previous is not None and previous!=pair)
            previous=pair
    return dict(symbols=len(errors["zero"]),bits={k:fsum(v) for k,v in errors.items()},
                routes=[routes[p] for p in PAIRS],switches=switches)


def generate(table,prior,count=512,limit=128):
    rng=Random(528028)
    cache={}
    decoded=[]
    outcomes=[]
    finished=0
    lengths=[]
    for _ in range(count):
        raw=bytearray()
        ended=False
        for _ in range(limit):
            suffix=bytes(raw[-MAXIMUM:])
            if suffix not in cache:
                keys=contexts(suffix)
                cdf=list(accumulate(prob(table,keys,y) for y in ALPHABET))
                require(abs(cdf[-1]-1.)<1.e-12,"mass")
                cdf[-1]=1.
                cache[suffix]=cdf
            y=bisect_right(cache[suffix],rng.random())
            if y==STOP:
                ended=True
                break
            raw.append(y)
        lengths.append(len(raw))
        outcomes.append((ended,sha256(raw).hexdigest()))
        if ended:
            finished+=1
            try:
                decoded.append(raw.decode("utf-8"))
            except UnicodeDecodeError:
                pass
    words=list(filter(None,map(tidy,decoded)))
    training=set(map(tidy,prior))
    return dict(count=count,finished=finished,decoded=len(decoded),nonempty=len(words),
                distinct=len(set(words)),novel=sum(w not in training for w in words),
                distinct_novel=len(set(words)-training),mean_bytes=fsum(lengths)/count,
                longest=max(lengths),results=digest(outcomes))
