"""Preload all baselines or bill fresh cold transfers. Optimize warm routing exactly under TV drift."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys

from . import train as t
from prefix import root

b,w,d,o,check=t.b,t.w,t.d,t.o,t.check
HERE=t.HERE
MODES=("continuous","window","per_block")
BILLS=("enter","return","reopen")
SIZES=(1,2,10,100)


def select(repo):
    report,(material,first,policies),clock=t.run(repo)
    check(report==json.loads((HERE/"selection.json").read_bytes()))
    blocks,workers,slots=material
    second=t.changes(workers,slots,(1,2))
    public=json.loads((t.live.HERE/"results.json").read_bytes())
    check(root(first+second)==public["digest"])
    return material,first,second,policies,public,clock


def cold(workers,order,teachers):
    """Sum the same exact integer rows on each subtree. No data are shared by the alternative optimizer."""
    payloads={}
    total=0
    for j in teachers:
        for i in reversed(d.ORIGINAL):
            data=workers[order[i-1]].bases[j]
            for child in w.children(i):
                data=w.add(data,payloads[child])
            total+=t.live.fee(data)
            payloads[i]=data
    return total


def minimum_cold(workers):
    # Any branch of size three has at least this much charge, no matter which three holders it receives.
    def price(ids):
        value=0
        for k in range(3):
            sys=workers[ids[0]].bases[k]
            for j in ids[1:]:
                sys=w.add(sys,workers[j].bases[k])
            value+=t.live.fee(sys)
        return value
    sizes=Counter(sum(w.contains(i,j) for j in d.ORIGINAL) for i in d.ORIGINAL)
    leaf=sorted(price([i]) for i in d.ORIGINAL)
    triples=[price(ids) for ids in combinations(d.ORIGINAL,3)]
    check(sizes[1]==13 and sizes[3]==6)
    # Remaining branches cost at least their three request and response headers.
    low=sum(leaf[:sizes[1]])+sizes[3]*min(triples)+(24-sizes[1]-sizes[3])*6*w.HEADER.size
    return dict(sizes=dict(sizes),leaves=sum(leaf[:sizes[1]]),minimum_triple=min(triples),
                triples=len(triples),lower=low)


def scenarios(count):
    return {"enter":(t.MOVE,1),"return":(2*t.MOVE,1),"reopen":(count*2*t.MOVE,count)}


def radius(kind,requested,n,count):
    if kind=="continuous":
        return requested
    check(kind in ("window","per_block"))
    return o.discrete(requested,n*count if kind=="window" else n)


def cut(front,count,fee,n):
    point=o.crossing(front,count,fee)
    def ceil(scale):
        return str(F(-(-point*scale//1),scale))
    return dict(continuous=str(point),continuous_float=float(point),window=ceil(n*count),
                per_block=ceil(n))


def grid(batch,front,charges,lower):
    """Return signed savings. Global lower and upper are for the remap-first cold protocol."""
    n=len(batch)
    check(lower<=min(charges.values()))
    home=d.ORIGINAL
    base=charges[home]
    no_change=sum(v*b.depth(i) for i,v in batch)
    ids={order:j for j,order in enumerate(charges)}
    models=[dict(digest=root(order),cold=charges[order],nominal=sum(o.values(batch,order)))
            for order in charges]
    @lru_cache(None)
    def fixed(order,rho):
        return o.direct(o.values(batch,order),rho)
    @lru_cache(None)
    def optimal(rho,multiplier,fee):
        return o.choose(batch,front,rho,multiplier,fee)
    headers=("nominal_default","critical","rows")
    tables={}
    for count in SIZES:
        for name,(fee,cold_rounds) in scenarios(count).items():
            rows=[]
            for requested in b.RADII:
                for kind in MODES:
                    rho=radius(kind,requested,n,count)
                    extra,choice=optimal(rho,count,fee)
                    # For each candidate include its actual remapped cold price and return charge.
                    def cost(order):
                        return count*fixed(order,rho)+cold_rounds*(charges[order]-base)+(fee if order!=home else 0)
                    paid=cost(choice)
                    low,which=min((cost(order),ids[order]) for order in charges)
                    optimistic=extra+cold_rounds*(lower-base)
                    check(optimistic<=low<=min(paid,0) and extra<=0)
                    rows.append([str(requested),kind,str(rho),ids[choice],str(-extra),
                                 str(-paid),which,str(-low),str(-optimistic)])
            tables[f"{count}/{name}"]=dict(zip(headers,(count*no_change+cold_rounds*base,
                  cut(front,count,fee,n),rows),strict=True))
    return dict(placements=models,columns=["requested","frequency","effective","preload_id",
            "preload_exact","remap_first_same","best_observed_id","best_observed","upper_global"],
            tables=tables)


def run(repo):
    start=t.a.tick()
    (_,workers,slots),first,second,policy,public,rebuild=select(repo)
    batch=first+second
    stamp=t.a.tick()
    front,proof=o.scan(batch)
    elapsed=t.a.elapsed(stamp)
    stamp=t.a.tick()
    extra={d.ORIGINAL,b.shuffled(),b.by_weight(Counter(slots)),*policy.values(),*(row[4] for row in front)}
    weights=Counter()
    for i,value in batch:
        weights[i]+=value
    extra.add(b.by_weight(weights))
    charges={order:cold(workers,order,range(3)) for order in sorted(extra)}
    for name,item in public["paths"].items():
        check(any(root(order)==item["order"] and price==item["bytes"]["cold"]
                  for order,price in charges.items()))
    lower=minimum_cold(workers)
    times=t.a.elapsed(stamp)
    stamp=t.a.tick()
    result=grid(batch,front,charges,lower["lower"])
    check(result["tables"]["1/return"]["nominal_default"]==public["paths"]["original"]["bytes"]["data"])
    results=dict(first=sha256((HERE/"selection.json").read_bytes()).hexdigest(),proof=proof,
                 sources=root(batch),front=t.records(front),cold_bound=lower,**result)
    return results,dict(rebuild=rebuild,optimize=elapsed,cold=times,grid=t.a.elapsed(stamp),total=t.a.elapsed(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
