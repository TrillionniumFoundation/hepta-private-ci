"""Bracket or prove the nearest pure head separately for each archived original."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from ..student_teacher_headretain import dualcheck as prior
from . import native

d=native.d
c,m,g,r,eq,check=d.c,d.m,d.g,d.r,d.eq,d.check
MAX_CUTS=128
FILES=("PLAN.md","__init__.py","signed.cc","native.py","test_native.py","fit.py","test_fit.py")
RETAIN=("rank.json","rankcheck.json","signed.json","dual.json","dualcheck.json")


def inputs():
    files={k:sha256((native.HERE/k).read_bytes()).hexdigest() for k in FILES}
    data={k:(g.HERE/k).read_bytes() for k in RETAIN}
    files.update({k:sha256(v).hexdigest() for k,v in data.items()})
    return files,{k:json.loads(v) for k,v in data.items()}


def setup(a,h,bases,saved,mode):
    # Reuse only necessary rows from the old public archives. Recompute their applicability.
    initial=prior.initial(a,h,bases,saved["signed.json"][mode]["proofs"])
    info=saved["dual.json"]["results"][mode]
    for terms in info["cuts"]:
        key,ids=prior.cuts(terms,a,h,bases)
        for i in ids:
            initial[i].add(key)
    return initial


def upper(a,h,bases,mode,direction,saved):
    if mode=="scope":
        weights=bases.copy()
        for i,(tag,w,*_) in enumerate(saved["dual.json"]["results"][mode]["verdicts"]):
            check(tag=="head")
            for j,value in w:
                weights[i,j]=value
    else:
        info=saved["rank.json"]["results"][mode]
        u=np.asarray(info["proposals"]["last_pivot"]["direction"],np.int64)
        pivots,form=eq.eliminate(a[info["forced"]],reversed(range(85)))
        weights,_=eq.update(bases,a,h,direction,u,pivots,form)
    check(abs(weights).max()<=g.CAP and (weights@a.T>=h).all())
    return weights


def process(proc,a,h,bases,high,groups,number):
    matrix=d.template(a)
    cuts=[]
    records=[]
    for j in range(number):
        base=bases[j]
        w=high[j]
        ceiling=int(np.sum(base!=w))
        floor=nodes=0
        start=len(cuts)
        reason="exact"
        while floor<ceiling:
            status,mask,calls=native.choose(proc,groups[j],floor)
            nodes+=calls
            if status==-1:
                reason="cap"
                break
            if status==0:
                floor+=1
                continue
            if len(cuts)-start>=MAX_CUTS:
                reason="iterations"
                break
            selected=native.fields(mask)
            trial=d.oracle(a,h,base,selected,matrix)
            if trial is None:
                result=d.proposal(a,h,base,selected)
                if result is None:
                    reason="not_certified"
                else:
                    w=result
                    ceiling=int(np.sum(base!=w))
                    check(ceiling==floor)
                break
            tag,ids=prior.cuts(trial,a,h,bases)
            check(j in ids and not tag&mask and tag not in groups[j])
            cuts.append(trial)
            # Only transfer a cut to bases whose residual is strictly positive.
            for i in ids:
                groups[i].add(tag)
        edit=[[int(i),int(w[i])] for i in np.flatnonzero(w!=base)]
        check(floor<=len(edit)==ceiling and (reason=="exact")==(floor==ceiling))
        records.append([floor,ceiling,reason,edit,start,len(cuts),nodes])
    return cuts,records


def run(repo,reference,mode_count):
    stamp=c.tick()
    files,saved=inputs()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    bases,count=np.unique(q,axis=0,return_counts=True)
    total=1 if mode_count=="pilot" else len(bases)
    costs=dict(setup=c.time_since(stamp))
    now=c.tick()
    proc=native.build()
    costs["build"]=c.time_since(now)
    result={}
    for mode in m.MODES:
        now=c.tick()
        guide=r.direction(mode)
        a,h,_=g.table(r.keys_for(cases,mode),guide)
        initial=setup(a,h,bases,saved,mode)
        high=upper(a,h,bases,mode,guide,saved)
        ready=c.time_since(now)
        work=c.tick()
        cuts,records=process(proc,a,h,bases,high,initial,total)
        bins=Counter()
        for rec,n in zip(records,count[:total],strict=True):
            bins[str(rec[0])+"-"+str(rec[1])]+=int(n)
        result[mode]=dict(cuts=cuts,records=records,times=dict(bins))
        costs[mode]=dict(prepare=ready,solve=c.time_since(work))
    costs["total"]=c.time_since(stamp)
    check(files==inputs()[0])
    return dict(files=files,versions=total,limit=MAX_CUTS,calls=native.LIMIT,results=result),costs


if __name__=="__main__":
    check(len(sys.argv)==5 and sys.argv[4] in ("pilot","all"))
    m.p.emit(*run(*map(Path,sys.argv[2:4]),sys.argv[4]),Path(sys.argv[1]))
