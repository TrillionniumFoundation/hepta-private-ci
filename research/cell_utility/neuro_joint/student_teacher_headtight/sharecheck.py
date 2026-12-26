"""Independent verifier for shared mutable positions. No native solver or LP invocations."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from . import verify as v

m,g,r,c,p,check=v.m,v.g,v.r,v.c,v.p,v.check


def project(mask):
    touched=0
    for j in range(85):
        if (mask>>(2*j))&3:
            touched|=1<<(2*j)
    check(touched.bit_count()>0)
    return touched


def audit(keys,d,stream,q,info,saved,mode,individual):
    models,order,inverse=np.unique(q,axis=0,return_index=True,return_inverse=True)
    check(np.array_equal(stream,stream[::-1]) and np.array_equal(stream[order][inverse.ravel()],stream))
    places=set(info["positions"])
    check(len(places)==info["upper"]==len(info["positions"]) and all(0<=j<85 for j in places))
    changes=abs(stream-q)
    sizes=(changes>0).sum(axis=1)
    union=set(np.flatnonzero(changes.any(axis=0)).tolist())
    check(union<=places and abs(stream).max()<=8*(1<<24))
    check(info["profile"]==dict(modified=int(sizes.sum()),least=int(sizes.min()),most=int(sizes.max()),
          total_l1=int(changes.sum()),largest=int(changes.max()),union=len(union)))
    blocks=p.v.raw.blocks(keys)
    target=p.v.raw.rate(blocks,d[None,:])
    check(p.v.raw.matches(p.v.raw.rate(blocks,stream[order]),target).all())
    a,h,_=p.v.rows(keys,d)
    groups=v.load_rows(a,h,models,saved,mode)
    for proof in individual["cuts"]:
        v.add(groups,a,h,models,proof)
    for i,proof in info["cuts"]:
        check(i in v.add(groups,a,h,models,proof))
    required={project(mask) for group in groups for mask in group}
    lower=info["lower"]
    check(0<=lower<=len(union) and (lower==len(places))==(info["reason"]=="exact"))
    single=[item[0] for item in individual["records"]]
    check(len(single)==len(models))
    maximal=max(single)
    # The independently audited individual optimum is a valid floor. If a stronger floor
    # is claimed, rule out the preceding common budget with unsigned hit sets.
    if lower>maximal:
        possible,states=p.exists(required,lower-1)
    else:
        possible,states=p.exists(groups[single.index(maximal)],lower-1)
    check(not possible)
    return dict(lower=lower,upper=len(union),states=states,positions=sorted(union),independent=maximal,
        histogram={str(int(j)):int(np.sum(sizes==j)) for j in np.unique(sizes)})


def run(repo,reference,receipt):
    stamp=c.tick()
    hashes,saved=v.fit.inputs()
    root=v.fit.native.HERE
    raw=(root/"shared.json").read_bytes()
    report=json.loads(raw)
    prev=(root/"all.json").read_bytes()
    records=json.loads(prev)
    check(records["files"]==hashes and sha256(prev).hexdigest()==report["prior"])
    candidate=receipt.read_bytes()
    check(sha256(candidate).hexdigest()==report["digest"])
    weights=np.frombuffer(candidate,dtype="<i4").reshape(2,433,85).astype(np.int64)
    cases=g.source.b.groups(repo)
    q=r.inputs(reference)
    costs=dict(setup=c.time_since(stamp))
    results={}
    for mode,w in zip(m.MODES,weights,strict=True):
        now=c.tick()
        results[mode]=audit(r.keys_for(cases,mode),r.direction(mode),w,q,report["results"][mode],
                             saved,mode,records["results"][mode])
        costs[mode]=c.time_since(now)
    costs["total"]=c.time_since(stamp)
    return dict(candidate=report["digest"],certificate=sha256(raw).hexdigest(),results=results),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
