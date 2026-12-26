"""Independent proof of signed lower bounds, including simultaneous-direction exclusions."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

from . import verify as v

c,m,r,g,check=v.c,v.m,v.r,v.g,v.check


def sign_rows(proofs,a,h,bases):
    clauses=[]
    for proof in proofs:
        values=set()
        cover=set()
        for i,j in proof:
            check(0<=i<=j<len(a))
            total=a[i]+a[j]
            clause=tuple(k+(85 if z<0 else 0) for k,z in enumerate(total) if z)
            check(0<len(clause)<=8)
            values.add(clause)
            cover.update(np.flatnonzero(bases@total<h[i]+h[j]).tolist())
        check(len(values)==1 and cover)
        clauses.append((values.pop(),cover))
    return clauses


def branch(keys,budget,exclusive):
    row_bits=sorted((sum(1<<int(k) for k in edge) for edge in keys),key=lambda m:(m.bit_count(),m))
    hits=[sum(1<<i for i,x in enumerate(row_bits) if x>>j&1) for j in range(170)]
    whole=(1<<len(row_bits))-1
    @lru_cache(maxsize=250000)
    def walk(todo,remaining,blocked):
        if not todo:
            return 0
        if remaining<=0:
            return -1
        first=None
        used=0
        count=0
        active=todo
        while active:
            low=active&-active
            mask=row_bits[low.bit_length()-1]&~blocked
            active-=low
            if not mask:
                return -1
            if first is None or first.bit_count()>mask.bit_count():
                first=mask
            if not used&mask:
                used|=mask
                count+=1
                if count>remaining:
                    return -1
        while first:
            bit=first&-first
            first-=bit
            field=bit.bit_length()-1
            ban=(1<<((field+85)%170)) if exclusive else 0
            found=walk(todo&~hits[field],remaining-1,blocked|ban)
            if found>=0:
                return found|bit
        return -1
    result=walk(whole,budget,0)
    if result<0:
        return None,walk.cache_info().misses
    check(result.bit_count()<=budget and all(result&x for x in row_bits))
    check(not exclusive or not (result&(result>>85)))
    return [i for i in range(170) if result>>i&1],walk.cache_info().misses


def review(info,a,h,q):
    models,freq=np.unique(q,axis=0,return_counts=True)
    clauses=sign_rows(info["proofs"],a,h,models)
    seen=set()
    totals=Counter()
    impossible=0
    effort=[0,0]
    witnesses=[]
    for group in info["groups"]:
        ids=set(group["models"])
        check(ids and not ids&seen)
        seen|=ids
        edges=[]
        for i in group["selected"]:
            clause,eligible=clauses[i]
            check(ids<=eligible)
            edges.append(clause)
        pick=set(group["minimum"])
        check(len(pick)==len(group["minimum"]) and all(pick&set(e) for e in edges))
        lower=len(pick)
        weight=sum(int(freq[i]) for i in ids)
        totals[lower]+=weight
        found,cost=branch(edges,lower-1,False)
        check(found is None)
        effort[0]+=cost
        if lower>11:
            found=None
        else:
            found,cost=branch(edges,11,True)
            effort[1]+=cost
        if found is None:
            impossible+=weight
        witnesses.append(found)
    check(seen==set(range(len(models))) and {str(i):k for i,k in totals.items()}==info["times"])
    return dict(counts=dict(totals),forbid_eleven=impossible,budget_eleven=witnesses,states=effort)


def run(repo,reference):
    stamp=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    raw=(g.HERE/"signed.json").read_bytes()
    record=json.loads(raw)
    costs=dict(setup=c.time_since(stamp))
    results={}
    for mode in m.MODES:
        now=c.tick()
        a,h,_=v.rows(r.keys_for(cases,mode),r.direction(mode))
        results[mode]=review(record[mode],a,h,q)
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(stamp)
    return dict(certificate=g.sha256(raw).hexdigest(),results=results),costs


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
