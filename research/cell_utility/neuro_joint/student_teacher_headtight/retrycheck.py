"""Verify the same disputed candidate as the first shared solve and replay in pure integer arithmetic."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import sharecheck as v

g,m,c,r,p,check=v.g,v.m,v.c,v.r,v.p,v.check
DISPUTED=[11,15,18,23,25,26,27,28,32,40,41,45,47,50,53,61,70]


def check_stream(info,q,w,keys,d):
    check(info["positions"]==DISPUTED and len(DISPUTED)==17 and not info["failed"])
    idx=np.unique(q,axis=0,return_index=True,return_inverse=True)
    check(np.array_equal(w,w[::-1]) and np.array_equal(w[idx[1]][idx[2].ravel()],w))
    used=(q!=w).any(axis=0)
    check(np.flatnonzero(used).tolist()==DISPUTED and np.max(abs(w))<=1<<27)
    x=p.v.raw.blocks(keys)
    expected=p.v.raw.rate(x,d[None,:])
    check(p.v.raw.matches(p.v.raw.rate(x,w),expected).all())
    delta=abs(q-w)
    count=(delta!=0).sum(axis=1)
    check(info["profile"]==dict(modified=int(count.sum()),least=int(count.min()),most=int(count.max()),
            union=int(used.sum()),largest=int(delta.max()),total_l1=int(delta.sum())))
    return {str(int(k)):int((count==k).sum()) for k in np.unique(count)}


def run(repo,reference,archive):
    stamp=c.tick()
    root=v.v.fit.native.HERE
    raw=(root/"retry.json").read_bytes()
    record=json.loads(raw)
    previous=(root/"shared.json").read_bytes()
    check(sha256(previous).hexdigest()==record["prior"])
    check(json.loads(previous)["results"]["prefix"]["reason"]=="unknown")
    members=archive.read_bytes()
    check(sha256(members).hexdigest()==record["digest"])
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    keys=r.keys_for(cases,"prefix")
    d=r.direction("prefix")
    prior=json.loads((root/"all.json").read_bytes())
    hashes,inputs=v.v.fit.inputs()
    check(hashes==prior["files"])
    saved=prior["results"]["prefix"]
    models=np.unique(q,axis=0)
    a,h,_=p.v.rows(keys,d)
    selection=v.v.load_rows(a,h,models,inputs,"prefix")
    for term in saved["cuts"]:
        v.v.add(selection,a,h,models,term)
    costs=dict(setup=c.time_since(stamp))
    now=c.tick()
    bound=max(z[0] for z in saved["records"])
    i=next(j for j,z in enumerate(saved["records"]) if z[0]==bound)
    test,nodes=p.exists(selection[i],16)
    check(not test and bound==17)
    costs["lower"]=c.time_since(now)
    now=c.tick()
    upper=None
    if not record["result"]["failed"]:
        w=np.frombuffer(members,dtype="<i4").astype(np.int64).reshape(433,85)
        upper=check_stream(record["result"],q,w,keys,d)
    else:
        check(not len(members))
    costs["upper"]=c.time_since(now)
    costs["total"]=c.time_since(stamp)
    return dict(previous=record["prior"],source=sha256(raw).hexdigest(),
        lower=bound,states=nodes,witness=i,histogram=upper,upper=17 if upper else None),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
