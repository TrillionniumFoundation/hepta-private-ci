"""Compute a smallest certificate for each fixed path. All gains are unrounded right minus left."""
from itertools import combinations
from math import prod

from sense_prepare import check


def sign(rows,picked,positive,strict):
    edge = 0 if positive else 1
    v = sum((triplet[2] if i in picked else triplet[edge]) for i,triplet in enumerate(rows))
    margin = v if positive else -v
    return margin>0 if strict else margin>=0


def best(rows,up,local):
    """For each possible budget, best signed lower bound on the second proposal's margin."""
    margin = [low if up else -high for low,high,_ in rows]
    reward = [(exact if up else -exact)-z for z,(_,_,exact) in zip(margin,rows,strict=True)]
    pool = [i for i,(lo,hi,_) in enumerate(rows) if lo!=hi]
    check(all(v>=0 for v in reward),"nonnegative effect")
    initial = sum(margin)
    table = {}
    if local is None:
        seq = sorted(pool,key=lambda i:(-reward[i],i))
        for n in range(len(seq)+1):
            table[n] = (initial+sum(reward[i] for i in seq[:n]),tuple(seq[:n]))
    else:
        check(len(pool)<=12,"limited first buckets")
        for n in range(len(pool)+1):
            for choice in combinations(pool,n):
                if not sign(rows,choice,local,local):
                    continue
                value = initial+sum(reward[i] for i in choice)
                if n not in table or value>table[n][0]:
                    table[n] = value,choice
    return table


def optimum(rows,path):
    q,u,t,v = path
    den = prod(len(r) for r in rows[:4])
    # Independent calculation of the four weights from training-action counts.
    right,left = 2+q+u,5-q-u
    coeff = [left+right,q*left+(2-q)*right,u*left+(1-u)*right,left+right]
    local = [q,u if q else None,None,None]
    data = {0:(0,())}
    for j,bucket in enumerate(rows[:4]):
        table = best(bucket,t,local[j])
        factor = coeff[j]*(den//len(bucket))
        after = {}
        for n,(prior,keys) in data.items():
            for m,(point,choice) in table.items():
                value = prior+factor*point
                if n+m not in after or value>after[n+m][0]:
                    after[n+m] = value,keys+(choice,)
        data = after
    cost = min(n for n,(bound,_) in data.items() if bound>=t)
    chosen = data[cost][1]
    if t==u:
        return [*chosen,()]
    # The last acceptance is a separate comparison. Strict only for a change.
    final = best(rows[4],v,None)
    k = min(m for m,(bound,_) in final.items() if bound>=int(u!=v))
    return [*chosen,final[k][1]]


def holds(rows,path,selected):
    q,u,t,v = path
    if not sign(rows[0],selected[0],q,q):
        return False
    if q:
        if not sign(rows[1],selected[1],u,u):
            return False
    elif u:
        return False
    coeff = [7,7 if q else 4,2+q,7]
    den = prod(len(r) for r in rows[:4])
    val = 0
    for j,bucket in enumerate(rows[:4]):
        val += coeff[j]*(den//len(bucket))*sum(row[2] if i in selected[j] else row[1-t]
                                               for i,row in enumerate(bucket))
    return int(val>0)==t and (v==u if t==u else sign(rows[4],selected[4],v,int(u!=v)))


def brute(rows,path,certificate):
    check(holds(rows,path,certificate),"witness")
    pool = [(j,i) for j,bucket in enumerate(rows) for i,(lo,hi,_) in enumerate(bucket) if lo<hi]
    if len(pool)>13:
        return 0
    for k in range(sum(map(len,certificate))):
        for chosen in combinations(pool,k):
            parts = [tuple(i for s,i in chosen if s==j) for j in range(5)]
            check(not holds(rows,path,parts),"shorter witness")
    return 1
