"""Signed pair cuts. The minimum is a relaxation, allowing opposite signs on the same coordinate."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import sys

import numpy as np

from . import pairs as p

c,m,r,g,check=p.c,p.m,p.r,p.g,p.check


def collect(a,h,q):
    residual=h-q@a.T
    records={}
    for j,v in enumerate(a):
        sums=a[:j+1]+v
        rows=np.flatnonzero(np.count_nonzero(sums,axis=1)<=8)
        bits=np.concatenate((sums[rows]>0,sums[rows]<0),axis=1)
        keys=np.packbits(bits,axis=1,bitorder="little")
        failures=np.packbits(residual[:,rows].T+residual[:,j]>0,axis=1,bitorder="little")
        for i,mask,active in zip(rows,keys,failures,strict=True):
            valid=int.from_bytes(active.tobytes(),"little")
            if valid:
                group=int.from_bytes(mask.tobytes(),"little")
                check(group>0)
                known,proof=records.setdefault(group,[0,[]])
                if valid&known!=valid:
                    proof.append([int(i),j])
                    records[group][0]=valid|known
    return records


def optimum(keys,n=170):
    # Discard columns whose incidence is dominated in every remaining clause, justified
    # only under the stated relaxation without mutual exclusions.
    hits=[sum(1<<i for i,k in enumerate(keys) if k>>j&1) for j in range(n)]
    @lru_cache(maxsize=100000)
    def visit(need):
        if not need:
            return 0
        mask=keys[(need&-need).bit_length()-1]
        candidates=sorted(p.coords(mask),key=lambda j:-(hits[j]&need).bit_count())
        solved=[]
        for j in candidates:
            rest=need&~hits[j]
            if any(case&rest==case for case,_ in solved):
                continue
            solved.append((rest,(1<<j)|visit(rest)))
        return min((answer for _,answer in solved),key=lambda x:(x.bit_count(),x))
    answer=visit((1<<len(keys))-1)
    return list(p.coords(answer)),visit.cache_info().misses


def report(cases,mode,q):
    a,h,_=g.table(r.keys_for(cases,mode),r.direction(mode))
    unique,freq=np.unique(q,axis=0,return_counts=True)
    clauses=collect(a,h,unique)
    index={}
    records=[]
    known={}
    histogram=Counter()
    for i in range(len(unique)):
        selected=p.compress(mask for mask,(eligible,_) in clauses.items() if eligible>>i&1)
        indices=tuple(index.setdefault(mask,len(index)) for mask in selected)
        if indices not in known:
            chosen,states=optimum(selected)
            known[indices]=len(records)
            records.append(dict(models=[],selected=indices,minimum=chosen,states=states))
        dst=records[known[indices]]
        dst["models"].append(i)
        histogram[len(dst["minimum"])]+=int(freq[i])
    return dict(times=dict(histogram),groups=records,proofs=[clauses[mask][1] for mask in index])


def run(repo,reference):
    stamp=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    times=dict(prepare=c.time_since(stamp))
    results={}
    for mode in m.MODES:
        now=c.tick()
        results[mode]=report(cases,mode,q)
        times[mode]=c.time_since(now)
    times["total"]=c.time_since(stamp)
    return results,times


if __name__=="__main__":
    check(len(sys.argv)==4)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
