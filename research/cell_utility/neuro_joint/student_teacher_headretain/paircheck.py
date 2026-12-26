"""Independently replay two-row witnesses and exclude smaller supports by branching."""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
import sys

import numpy as np

from . import verify as v

g,c,m,r,check=v.g,v.c,v.m,v.r,v.check


def smaller(edges,budget):
    masks=sorted(map(int,edges),key=lambda k:(k.bit_count(),k))
    @lru_cache(maxsize=200000)
    def trial(keep,left):
        if not keep:
            return True
        if left<=0:
            return False
        used=0
        disjoint=0
        for i in keep:
            if not masks[i]&used:
                used|=masks[i]
                disjoint+=1
                if disjoint>left:
                    return False
        first=masks[keep[0]]
        for j in range(85):
            if (first>>j)&1 and trial(tuple(i for i in keep if not (masks[i]>>j)&1),left-1):
                return True
        return False
    return trial(tuple(range(len(masks))),budget),trial.cache_info().misses


def check_family(info,kind,coverage,weights,assigned):
    check(info["kind"]==kind)
    if kind=="part":
        listed=info["models"]
        ids=set(listed)
        check(len(ids)==len(listed) and not (assigned&ids))
        assigned.update(ids)
    else:
        ids=set(range(len(weights)))
    check(info["count"]==sum(int(weights[i]) for i in ids))
    choices=set(info["chosen"])
    check(len(choices)==info["lower"] and min(choices)>=0 and max(choices)<85)
    for key in info["masks"]:
        check(any(int(key)&(1<<i) for i in choices))
        if kind=="shared":
            check(len(coverage[key])>0)
        else:
            check(ids<=coverage[key])
    possible,states=smaller(info["masks"],len(choices)-1)
    check(not possible)
    return states


def verify(q,a,h,family,limit):
    bases,repeat=np.unique(q,axis=0,return_counts=True)
    coverage={}
    for tag,proofs in family["certificates"].items():
        check(0<int(tag).bit_count()<=limit)
        eligible=set()
        for i,j in proofs:
            check(0<=i<=j<len(a))
            row=a[i]+a[j]
            threshold=h[i]+h[j]
            check(sum(1<<k for k,v in enumerate(row) if v)==int(tag))
            eligible.update(np.flatnonzero(bases@row<threshold).tolist())
        coverage[tag]=eligible
    visited=set()
    histogram=Counter()
    states=0
    general,shared,*groups=family["families"]
    for item,kind in ((general,"universal"),(shared,"shared")):
        states+=check_family(item,kind,coverage,repeat,visited)
    for info in groups:
        states+=check_family(info,"part",coverage,repeat,visited)
        histogram[info["lower"]]+=info["count"]
    check(sum(histogram.values())==len(q) and visited==set(range(len(bases))))
    return dict(universal=general["lower"],shared=shared["lower"],times=dict(histogram),states=states)


def run(repo,reference):
    stamp=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    proof=(g.HERE/"pairs.json").read_bytes()
    saved=json.loads(proof)
    check(saved["limit"]==8)
    cost=dict(setup=c.time_since(stamp))
    reports={}
    for mode in m.MODES:
        now=c.tick()
        a,h,_=v.rows(r.keys_for(cases,mode),r.direction(mode))
        reports[mode]=verify(q,a,h,saved["report"][mode],8)
        cost[mode]=c.time_since(now)
    cost["total"]=c.time_since(stamp)
    return dict(certificate=g.sha256(proof).hexdigest(),reports=reports),cost


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
