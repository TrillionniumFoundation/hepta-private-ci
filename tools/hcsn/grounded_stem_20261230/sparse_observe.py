"""An adaptive finite-set editor. Only the query service has the target edges."""
from collections import Counter
from hashlib import sha256
import json
import numpy as np
from . import hia_action
from .scale_replay import require

CAP=256
ORDER=5


def basis(n):
    require(type(n)==int and 1<=n<=CAP,"domain")
    return np.arange(1,n+1,dtype=np.int64)[:,None]**np.arange(ORDER+1)


def roots(sums,n):
    """Newton identities over exact Python integers followed by finite-domain evaluation."""
    d=len(sums)
    require(1<=n<=CAP and 0<d<=ORDER and all(type(v)==int and 0<v<2**53 for v in sums),
            "power sums domain")
    # e_k is the sum of products of k distinct roots.
    e=[1]
    for k in range(1,d+1):
        v=sum((-1)**j*sums[j]*e[k-1-j] for j in range(k))
        q,rem=divmod(v,k)
        require(not rem and q>0,"not integral")
        e.append(q)
    answer=[]
    for x in range(1,n+1):
        y=1
        for j in range(1,d+1):
            y=x*y+(-1)**j*e[j]
        if not y:
            answer.append(x-1)
    require(len(answer)==d and all(sum((x+1)**k for x in answer)==sums[k-1]
                        for k in range(1,d+1)),"invalid finite set")
    return answer


def pick(rem):
    """Return the smallest positive remaining degree, then the smallest index."""
    active=[i for i,d in enumerate(rem) if d>0]
    require(bool(active),"empty")
    calls=0
    def best(ids):
        nonlocal calls
        result,_=hia_action.choose([[int(rem[i]),int(i)] for i in ids],[-257,-1],-65536,1)
        calls+=1
        require(0<=result<len(ids),"no legal choice")
        return ids[result]
    short=[best(active[i:i+64]) for i in range(0,len(active),64)]
    j=best(short) if len(short)>1 else short[0]
    require(j==min(active,key=lambda i:(rem[i],i)),"HIA selection")
    return j,calls


def recover(n,observe,choose=pick):
    """Discover an unknown graph from degree and power-sum readings, no access to its rows."""
    basis(n)
    log=[]
    def read(i,j):
        x=observe(i,j)
        require(type(x)==int and 0<=x<2**53,"not an exact aggregate")
        log.append((i,j,x))
        return x
    degrees=[read(i,0) for i in range(n)]
    require(all(0<=d<n for d in degrees) and sum(degrees)%2==0,"degree sequence")
    neighbors=[set() for _ in range(n)]
    discovered=[]
    rem=degrees.copy()
    rounds=[]
    hia=0
    while any(rem):
        remaining=[j for j,d in enumerate(rem) if d>0]
        k=len(remaining)
        require(max(rem)<k,"residual degree sequence")
        forced=[j for j in remaining if rem[j]==k-1]
        if forced:
            i=forced[0]
            new=[j for j in remaining if i!=j]
            tag="forced"
        else:
            i,calls=choose(rem)
            hia+=calls
            require(1<=rem[i]<=ORDER,"unresolved high-degree core")
            p=[read(i,j)-sum((x+1)**j for x in neighbors[i]) for j in range(1,rem[i]+1)]
            new=roots(p,n)
            tag="measured"
        require(len(new)==rem[i] and i not in new and all(j not in neighbors[i] and rem[j]>0 for j in new),
                "inconsistent neighbors")
        rounds.append([i,len(new),tag])
        for j in new:
            neighbors[i].add(j)
            neighbors[j].add(i)
            discovered.append((min(i,j),max(i,j)))
            rem[j]-=1
            rem[i]-=1
        require(not rem[i],"incomplete")
    require(all(len(x)==d for x,d in zip(neighbors,degrees,strict=True)),"degree check")
    pair_count=len(discovered)
    again=sum((d+1) for d in degrees)
    return discovered,dict(order_histogram=dict(sorted(Counter(x[1] for x in log).items())),
            rounds=len(rounds),directed_memberships=n*(n-1),edges=pair_count,degrees=n,
            scalar_readings=len(log),upper_bound=n+pair_count,independent_rows_cost_unbounded=again,
            forced_edges=sum(v for _,v,t in rounds if t=="forced"),hia_calls=hia,
            transcript_sha256=sha256(json.dumps([log,rounds]).encode()).hexdigest())
