"""Retry an unresolved common support in original coordinates, keeping all old settings."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp

from . import shared as s

r,g,m,c,check=s.r,s.g,s.m,s.c,s.check


def retry(a,h,base,ids):
    # A feasibility problem, no one-norm objective or positive/negative splitting.
    # The solver status cannot certify a solution. Evaluate every integer comparison.
    start=base.copy()
    start[ids]=0
    demand=h-a@start
    trial=milp(np.zeros(len(ids)),integrality=1,bounds=Bounds(-g.CAP,g.CAP),
               constraints=LinearConstraint(a[:,ids],demand,np.inf),options={"node_limit":4096})
    if trial.x is None or not np.isfinite(trial.x).all() or abs(trial.x).max()>g.CAP+1:
        return None,int(trial.status)
    start[ids]=np.rint(trial.x).astype(np.int64)
    if abs(start).max()>g.CAP or not (a@start>=h).all():
        return None,int(trial.status)
    return start,int(trial.status)


def process(proc,a,h,models,initial,prior,earlier):
    order=sorted(range(len(models)),key=lambda j:(-earlier[j],j))
    groups=initial.copy()
    for i,proof in prior["cuts"]:
        tag,eligible=s.p.cuts(proof,a,h,models[i:i+1])
        check(eligible)
        groups.add(s.unsigned(tag))
        order.insert(0,order.pop(order.index(i)))
    status,answer,nodes=s.fit.native.choose(proc,groups,prior["lower"])
    check(status==1)
    ids=s.fit.native.fields(answer)
    check(len(ids)==prior["lower"] and max(ids)<85)
    costs=Counter()
    retried=[]
    failed=[]
    heads=models.copy()
    for i in order:
        costs["previous"]+=1
        w=s.proposal(a,h,models[i],ids)
        if w is None:
            w,code=retry(a,h,models[i],ids)
            retried.append([i,code])
            costs["retry"]+=1
        if w is None:
            failed.append(i)
        else:
            heads[i]=w
    return heads,dict(positions=ids,retried=retried,failed=failed,loads=dict(costs),states=nodes)


def run(repo,reference,out):
    stamp=c.tick()
    root=s.fit.native.HERE
    earlier=(root/"shared.json").read_bytes()
    prior=json.loads(earlier)
    raw=(root/"all.json").read_bytes()
    data=json.loads(raw)
    hashes,saved=s.fit.inputs()
    check(prior["prior"]==sha256(raw).hexdigest() and hashes==data["files"])
    q=r.inputs(reference)
    bases,rev=np.unique(q,axis=0,return_inverse=True)
    cases=g.source.b.groups(repo)
    mode="prefix"
    a,h,_=g.table(r.keys_for(cases,mode),r.direction(mode))
    baseline=prior["results"][mode]
    peers=data["results"][mode]
    check(baseline["reason"]=="unknown" and baseline["lower"]==17 and len(baseline["cuts"])==6)
    groups=s.initial(a,h,bases,saved,mode,peers)
    costs=dict(prepare=c.time_since(stamp))
    tick=c.tick()
    proc=s.fit.native.build()
    costs["build"]=c.time_since(tick)
    tick=c.tick()
    heads,info=process(proc,a,h,bases,groups,baseline,[x[0] for x in peers["records"]])
    costs["solve"]=c.time_since(tick)
    tick=c.tick()
    with out.open("xb") as f:
        if not info["failed"]:
            stream=heads[rev.ravel()]
            info["profile"]=g.description(q,stream,a,h)
            f.write(stream.astype("<i4").tobytes())
    costs["validate_write"]=c.time_since(tick)
    costs["total"]=c.time_since(stamp)
    return dict(prior=sha256(earlier).hexdigest(),digest=sha256(out.read_bytes()).hexdigest(),result=info),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
