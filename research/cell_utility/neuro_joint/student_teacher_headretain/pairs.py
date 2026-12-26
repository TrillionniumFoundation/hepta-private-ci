"""Lower bounds via positive linear combinations of two forced comparisons."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

from . import core as g

c,m,r,check=g.c,g.m,g.r,g.check
MAX_SIZE=8


def pairs(a,h,q):
    """Each applicable row sum needs a hit on its support, independently of all other values."""
    required=h-q@a.T
    terms={}
    observations=(1<<len(q))-1
    for j,v in enumerate(a):
        y=a[:j+1]+v
        chosen=np.flatnonzero(np.count_nonzero(y,axis=1)<=MAX_SIZE)
        masks=np.packbits(y[chosen]!=0,axis=1,bitorder="little")
        failures=np.packbits(required[:,chosen].T+required[:,j]>0,axis=1,bitorder="little")
        for i,bits,cases in zip(chosen,masks,failures,strict=True):
            key=int.from_bytes(bits.tobytes(),"little")
            failed=int.from_bytes(cases.tobytes(),"little")
            if not failed:
                continue
            check(key!=0)
            if key not in terms:
                terms[key]=[0,[]]
            if terms[key][0]&failed!=failed:
                terms[key][0]|=failed
                terms[key][1].append([int(i),j])
    return terms,observations


def compress(items):
    small=[]
    for key in sorted(items,key=lambda k:(k.bit_count(),k)):
        if all(v&key!=v for v in small):
            small.append(key)
    return small


def coords(value):
    while value:
        i=value&-value
        yield i.bit_length()-1
        value-=i


def minimum(group):
    # Prove the exact minimum number of coordinates needed to meet these necessary clauses.
    masks=tuple(compress(group))
    hit=[sum(1<<i for i,m in enumerate(masks) if (m>>j)&1) for j in range(85)]
    @lru_cache(maxsize=65536)
    def cover(need):
        if not need:
            return 0
        key=masks[(need&-need).bit_length()-1]
        candidates=sorted(coords(key),key=lambda j:-(hit[j]&need).bit_count())
        live=[]
        for j in candidates:
            remain=need&~hit[j]
            if not any(rest&remain==rest for rest,value in live):
                live.append((remain,(1<<j)|cover(remain)))
        return min((value for rest,value in live),key=lambda k:(k.bit_count(),k))
    proposal=cover((1<<len(masks))-1)
    return list(coords(proposal)),cover.cache_info().misses


def evidence(q,d,keys):
    a,h,_=g.table(keys,d)
    models,weights=np.unique(q,axis=0,return_counts=True)
    trials,universe=pairs(a,h,models)
    uniform=compress(mask for mask,(failed,_) in trials.items() if failed==universe)
    shared=compress(trials)
    used=set()
    concepts=[]
    def append(kind,masks,count):
        used.update(masks)
        support,nodes=minimum(masks)
        concepts.append(dict(kind=kind,chosen=support,nodes=nodes,count=count,lower=len(support),
                             masks=[str(key) for key in masks]))
    append("universal",uniform,433)
    append("shared",shared,433)
    rowset=defaultdict(list)
    for i in range(len(models)):
        subset=tuple(compress(mask for mask,(failed,_) in trials.items() if (failed>>i)&1))
        rowset[subset].append(i)
    for masks,indices in rowset.items():
        append("part",masks,int(weights[indices].sum()))
        concepts[-1]["models"]=indices
    return dict(distinct=len(models),raw=len(trials),compressed=len(used),
                certificates={str(k):trials[k][1] for k in used},families=concepts)


def run(repo,reference):
    stamp=c.tick()
    cases=g.source.b.groups(repo)
    q=r.inputs(reference)
    charges=dict(prepare=c.time_since(stamp))
    result={}
    for mode in m.MODES:
        now=c.tick()
        result[mode]=evidence(q,r.direction(mode),r.keys_for(cases,mode))
        charges[mode]=c.time_since(now)
    charges["total"]=c.time_since(stamp)
    return dict(limit=MAX_SIZE,report=result),charges


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
