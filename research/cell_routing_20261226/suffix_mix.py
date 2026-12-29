"""A per-message empirical expert. Reset before the first symbol of every word."""
from collections import Counter
from math import fsum,log2

from byte_cell import events
from byte_mix import Head,INITIAL,allowed,step
from massive_panel import require

PRIOR = (1/16,1/16,3/4,1/8)


def prefix_value(counts,valid,y):
    # All valid sets are fixed by at most four immediately preceding bytes.
    return (counts.get(y,0)+8/len(valid))/(sum(n for k,n in counts.items() if k in valid)+8)


def update(w,p):
    values = tuple(a*b for a,b in zip(w,p,strict=True))
    z = fsum(values)
    require(0.<z<=1.+1e-15,"predictive")
    return z,tuple(v/z for v in values)


def log_marginal(weights,losses):
    a = [loss-log2(w) for w,loss in zip(weights,losses,strict=True)]
    m = min(a)
    return m-log2(fsum(2**(m-x) for x in a))


def score(text,head,route=None,verify=False):
    scores = {k:[] for k in ("raw","u","z","h","word","old","mix")}
    prev,new = INITIAL,PRIOR
    counts = Counter()
    for keys,y in events(text):
        valid = allowed(keys[-1])
        values = head.values(keys,valid,y) if route is None or verify else None
        if route is not None:
            table = route(keys)
            actual = Head(table).values(keys,valid,y)
            if verify:
                require(table=={k:head.table[k] for k in keys if k in head.table},"counts")
                require(actual==values,"emissions")
            values = actual
        raw,_,u,z,h = values
        p = prefix_value(counts,valid,y)
        old,prev = step(prev,(u,z,h))
        mix,new = update(new,(u,z,h,p))
        for name,q in zip(scores,(raw,u,z,h,p,old,mix),strict=True):
            scores[name].append(-log2(q))
        counts[y] += 1
    bits = {k:fsum(v) for k,v in scores.items()}
    length = len(scores["mix"])
    gap = max(abs(bits[k]-log_marginal(w,[bits[j] for j in names]))
              for k,w,names in [("old",INITIAL,("u","z","h")),
                                ("mix",PRIOR,("u","z","h","word"))])
    require(gap<1e-8 and bits["mix"]<=bits["old"]+1+1e-8,"likelihood")
    return dict(symbols=length,bits=bits,gap=gap)
