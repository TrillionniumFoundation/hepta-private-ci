"""Independent lower bounds for any cold topology and an optimality certificate at large TV radius."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linprog

from . import run as r

d,w,t,b,o,x,check=r.d,r.w,r.t,r.b,r.o,r.x,r.check
HERE=r.HERE
SCALE=2**20


def material(repo,scratch):
    info=json.loads((HERE/"selection.json").read_bytes())
    check(info["files"]==r.identity())
    raw=scratch.read_bytes()
    check(sha256(raw).hexdigest()==info["selected"])
    blocks,workers,slots,batch,_,seeds,public=r.derive(repo)
    check(sha256(r.request(workers,seeds)).hexdigest()==info["input"])
    orders=[]
    check(len(raw)==24*len(seeds))
    for j,seed in enumerate(seeds):
        row=info["results"][str(j)]
        order=tuple(raw[24*j:24*(j+1)])
        check(t.root(order)==row["selected"] and r.profile(order)==r.profile(seed))
        check(x.cold(workers,order,range(3))==row["cold"])
        orders.append(order)
    return blocks,workers,slots,batch,public,orders


def pack_floor(leaves,groups,k):
    """Use only a strictly verified, rational dual. No LP optimality assumption."""
    nodes=sorted(leaves)
    rows=[]
    right=[]
    for tri,price in groups.items():
        rows.append([int(i in tri) for i in nodes]+[1,0])
        right.append(price)
    for who,price in leaves.items():
        rows.append([int(i==who) for i in nodes]+[0,1])
        right.append(price)
    objective=[-1]*len(nodes)+[-k,-1]
    fit=linprog(objective,A_ub=rows,b_ub=right,bounds=[(None,0)]*len(nodes)+[(None,None)]*2,
                method="highs")
    check(fit.success and np.isfinite(fit.x).all())
    p={i:min(0,round(float(v)*SCALE)) for i,v in zip(nodes,fit.x[:-2],strict=True)}
    a=min(SCALE*value-sum(p[i] for i in tri) for tri,value in groups.items())
    z=min(SCALE*value-p[i] for i,value in leaves.items())
    dual=[p[i] for i in nodes]+[a,z]
    check(all(sum(x*y for x,y in zip(row,dual,strict=True))<=limit*SCALE
              for row,limit in zip(rows,right,strict=True)))
    check(all(x<=0 for x in dual[:-2]))
    score=F(k*a+z+sum(p.values()),SCALE)
    return ceil(score),dict(dual=dual,scale=SCALE,exact=str(score),inequalities=len(rows))


def triple_bound(workers):
    def charge(group):
        result=0
        for src in range(3):
            data=workers[group[0]].bases[src]
            for k in group[1:]:
                data=w.add(data,workers[k].bases[src])
            result+=t.live.fee(data)
        return result
    leaves={i:charge((i,)) for i in d.ORIGINAL}
    groups={}
    for tri in combinations(d.ORIGINAL,3):
        low=sorted(leaves[i] for i in tri)[:2]
        groups[tri]=charge(tri)+sum(low)
    # Every tree has six disjoint size-three subtrees, twelve leaves inside them, one outside.
    shape=Counter(sum(w.contains(i,j) for j in d.ORIGINAL) for i in d.ORIGINAL)
    check(shape[1]==13 and shape[3]==6)
    lower,proof=pack_floor(leaves,groups,6)
    rest=5*3*(2*w.HEADER.size+1)
    previous=json.loads((x.HERE/"bounds.json").read_bytes())["cold_bound"]["lower"]
    return dict(lower=max(lower+rest,previous),previous=previous,triples=lower,rest=rest,proof=proof,
                prices=t.root([list(leaves.values()),list(groups.values())]))


def lines(batch):
    """For t<0 retain even non-beneficial lower lines. For t>=0 one event attains m."""
    inv=Counter(i for i,v in batch)
    n=len(batch)
    table=o.matrix(o.levels(len(inv)),{k:[v for i,v in batch if i==k] for k in inv})
    lows=sorted({v for row in table for vals,_ in row for v in vals if v<0})
    highs=sorted({vals[-1] for row in table for vals,_ in row if vals[-1]>0})
    check(highs and lows)
    start=highs[0]
    provisional=[(start,n*start,0,start),(n*start,0,start,start)]
    columns=tuple(x-1 for x in o.levels(len(inv)))
    maxima={m:o.instance(table,0,m)[1] for m in highs}
    trace=[]
    for level in lows:
        price,_=o.instance(table,level,0)
        for m in highs:
            total=o.arrange(price,maxima[m],columns)
            trace.append(total)
            provisional.append((total,n*(m-level),level,m))
    digest=t.root([lows,highs,trace])
    return provisional,digest


def enough(certificates,blocks,target):
    if any(not slope and blocks*value<target for value,slope,*_ in certificates):
        return None
    return max([F(0)]+[F(target-blocks*value,blocks*slope)
                    for value,slope,*_ in certificates if slope])


def certify(batch,orders,cold,home,lower,protocol):
    curves,proof=lines(batch)
    check(proof==protocol["proof"]["trace"])
    n=len(batch)
    check(r.profile(orders[0])==r.profile(d.ORIGINAL) and cold[0]<=home and min(cold)>=lower)
    # Duplicate effective radii may be billed under several retention schedules.
    values={}
    totals={}
    def at(rho):
        if rho not in values:
            p,q=rho.numerator,rho.denominator
            minimum=min(v*q+s*p for v,s,*_ in curves)
            values[rho]=(F(minimum,q),[o.direct(o.values(batch,order),rho) for order in orders])
        return values[rho]
    solved=0
    for count in x.SIZES:
        for name,(fee,starts) in x.scenarios(count).items():
            fixed=min(0,fee+starts*(cold[0]-home))
            target=fixed-fee-starts*(lower-home)
            cut=enough(curves,count,target)
            limits=None
            if cut is not None and cut<=1:
                limits=dict(continuous=str(cut),value=float(cut),
                            window=str(F(ceil(n*count*cut),n*count)),
                            per_block=str(F(ceil(n*cut),n)))
            rows=[]
            baseline=protocol["tables"][f"{count}/{name}"]["rows"]
            for step in baseline:
                requested,kind,effective=step[:3]
                effective=F(effective)
                changed,raw=at(effective)
                charges=[fee+count*cost+starts*(base-home) for cost,base in zip(raw,cold,strict=True)]
                best=min([0,*charges])
                optimistic=min(fixed,count*changed+fee+starts*(lower-home))
                check(optimistic<=best<=fixed and -best>=F(step[7]))
                if cut is not None and cut<=effective:
                    check(optimistic==best==fixed)
                solved+=int(optimistic==best)
                choice=-1 if best==0 else charges.index(best)
                rows.append([requested,kind,str(effective),choice,str(-best),str(-optimistic)])
            totals[f"{count}/{name}"]=dict(exact_at_or_above=limits,fixed_depth_saving=-fixed,rows=rows)
    return dict(certified_rows=solved,levels=len(curves),minimum_maximum=curves[0][3],
                columns=["requested","frequency","effective","choice","guaranteed","upper"],
                assignment_digest=proof,tables=totals)


def run(repo,scratch):
    start=t.a.tick()
    _,workers,_,batch,public,orders=material(repo,scratch)
    setup=t.a.elapsed(start)
    prices=[x.cold(workers,order,range(3)) for order in orders]
    home=public["paths"]["original"]["bytes"]["cold"]
    stamp=t.a.tick()
    lower=triple_bound(workers)
    low=t.a.elapsed(stamp)
    stamp=t.a.tick()
    protocol=json.loads((x.HERE/"bounds.json").read_bytes())
    report=certify(batch,orders,prices,home,lower["lower"],protocol)
    return dict(**report,cold=prices,lower=lower,home=home),dict(restore=setup,bound=low,
                 grid=t.a.elapsed(stamp),total=t.a.elapsed(start))


if __name__=="__main__":
    t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
