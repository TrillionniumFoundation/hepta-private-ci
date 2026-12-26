"""Exact routing probabilities with a compulsory home bank and sampled foreign authorizations."""
from collections import Counter
from fractions import Fraction as F
from math import comb
from ..context.route import EMPTY,accept,select


def entry(gate,owner,text):
    j,kind = gate.classify(text)
    return accept(owner*32+j,kind) if j>=0 else EMPTY


def profile(hits,caller,desired):
    own = hits.get(caller,EMPTY)
    c = Counter(x[0] for i,x in hits.items() if i!=caller)
    return own[0],own!=EMPTY and own[1]==desired,c[1],c[2]


def counts(n,w,row):
    level,right,weak,strong = row
    pool,take = n-1,w-1
    if not (0<=take<=pool and 0<=weak and 0<=strong and weak+strong<=pool
            and level in (0,1,2) and (level or not right)):
        raise ValueError("profile")
    ways = comb(pool,take)
    def one(top,total):
        return top*comb(pool-total,take-1) if take else 0
    none = comb(pool-weak-strong,take)
    if level==2:
        local = active = comb(pool-strong,take)
    elif level==1:
        local = none
        active = local+one(strong,strong)
    else:
        local = 0
        active = one(strong,strong)+one(weak,strong+weak)
    off = none if level==0 else 0
    exact = local if right else 0
    output = (exact,active-exact,off,ways-off-active)
    if min(output)<0 or sum(output)!=ways:
        raise ValueError("count conservation")
    return output


def curve(hist,n):
    result = []
    for width in range(1,n+1):
        den = comb(n-1,width-1)
        item = {}
        for k,profiles in hist.items():
            totals = [0]*4
            for x,t in profiles.items():
                for j,v in enumerate(counts(n,width,x)):
                    totals[j] += t*v
            item[k] = dict(zip(("correct","other","off","conflict"),
                               [str(F(q,den)) for q in totals],strict=True))
        result.append(dict(width=width,expectation=item))
    return result


def enrolled(row):
    return select(tuple(row.values())),len(row)
