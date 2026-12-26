"""Prepare public projected data for independent Rust fitting. Sends no fitted parameters."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from bridge_native import BOUND, SCALE, domain, encode, host
from grow_trial import dump
from probe_build import studies
from scout import LOCK
from teachers import HERE, require

NATIVE = "27b7c9a245cbe919cefa38cd23cd461cbd81a67cf9d09486e5a4172d8ba7cb1d"
MAGIC = b"CTR2"


def integer(v):
    return int(v).to_bytes(4,"little")


def table(x, y=None, indices=None):
    require(x.ndim==2 and x.shape[1]==24 and x.dtype==np.int64 and 128<=len(x)<65536 and
            (x[:,-1]==1).all() and np.isin(x,(0,1)).all(),"features")
    mask = x@SCALE
    if y is not None:
        require(y.shape==indices.shape==(len(x),) and np.isin(y,(-1,1)).all() and
                len(set(indices))==len(x) and min(indices)>0 and max(indices)<2**32,"training")
        mask -= (y<0)*(1<<23)
    else:
        require(indices is None,"test labels must be absent")
    body = mask.astype("<u4").view("u1").reshape(-1,4)[:,:3]
    if indices is not None:
        body = np.hstack([body,indices.astype("<u4").view("u1").reshape(-1,4)])
    return integer(len(x))+body.tobytes()


def moments(h,p,k):
    x,y = p.x[:k],p.y[:k]
    h.update((x.T@x).astype("<i8").tobytes())
    h.update(bytes(24*8))
    h.update((y@x).astype("<i8").tobytes())


def bounds(w):
    return (int(np.minimum(w[:-1],0).sum()+w[-1]),int(np.maximum(w[:-1],0).sum()+w[-1]))


def prepare(tau,tele):
    base = (HERE/"bridge_lock.json").read_bytes()
    ref = (HERE/"bridge_native.json").read_bytes()
    require(sha256(base).hexdigest()==LOCK and sha256(ref).hexdigest()==NATIVE,"evidence")
    lock,reference=json.loads(base),json.loads(ref)
    for k,v in lock["files"].items():
        require(sha256((HERE/k).read_bytes()).hexdigest()==v,"sources")
    material = studies(tau,tele)
    train,test = (br.panels(material,i) for i in (0,2))
    keys = sorted(train)
    require(len(keys)==20 and set(keys)==set(test),"cohorts")
    # A global ordinal map preserves equality across folds, including overlapping telecom train sets.
    ids = {v:j for j,v in enumerate(sorted({s for p in train.values() for s in p.sample}),1)}
    testing = [s for p in test.values() for s in p.sample]
    require(len(testing)==len(set(testing)),"test identity")
    stats,weights,scores,routes,both = (sha256() for _ in range(5))
    packet = bytearray(MAGIC)
    sizes = []
    for k in keys:
        t,e = train[k],test[k]
        require(set(t.sample).isdisjoint(e.sample),"within-panel intersection")
        indices = np.array([ids[s] for s in t.sample],np.int64)
        packet.extend(bytes([domain(k[0])])+table(t.x,t.y,indices)+table(e.x))
        moments(stats,t,None)
        moments(stats,t,128)
        sizes.append([*k,len(t.x),len(e.x)])
    cases = lock["training"]
    require(len(cases)==60 and set(cases)==set(reference["manifest"]),"cases")
    count = new_rows = observed = cube = over = half = 0
    tags = []
    for tag,receipt in sorted(cases.items()):
        scene,h,i = tag.rsplit("_",2)
        args = scene,int(h),int(i)
        old,pilot,new = br.roles(*args)
        parts = (*old,new)
        fit_ids = {sid for k in old for sid in train[k].sample}
        fit_ids.update(train[pilot].sample[:128])
        require(fit_ids.isdisjoint(sid for k in parts for sid in test[k].sample),"case overlap")
        packet.extend(bytes(keys.index(k) for k in (*old,pilot,new)))
        models,record = br.fit(*br.prep(train,*args))
        require(dump(receipt)==dump(record),"refit")
        w = np.stack((models[0]["frozen"],models[128]["soft"]))
        weights.update(w.astype("<i8").tobytes())
        for v in w:
            worst = max(map(abs,bounds(v)))
            cube,over = max(cube,worst),over+int(worst>BOUND)
        z,t,x0,y0,*_ = br.prep(train,*args)
        g = z.T@z
        w0 = br.factor(g+4*np.eye(24),z.T@t)
        a = 4*np.eye(24)+g/16
        w1 = br.factor(a+x0[:128].T@x0[:128],a@w0+x0[:128].T@y0[:128])
        for q,r in zip((w0,w1),w,strict=True):
            require(np.array_equal(br.quantize(q),r),"solves")
            half = max(half,float(abs(q*br.prefix.Q-r).max()))
        x = np.vstack([test[k].x for k in parts])
        schemas = np.concatenate([np.full(len(test[k].x),domain(k[0]),np.uint8) for k in parts])
        schema = domain(scene)
        recorded = reference["manifest"][tag]
        require(sha256(encode(schema,w,schemas,x)).hexdigest()==recorded["input"],"HIA input")
        out = host(schema,w,schemas,x)
        require(sha256(out).hexdigest()==recorded["output"],"HIA decisions")
        logits = x@w.T
        observed = max(observed,int(abs(logits).max()))
        require(observed<=BOUND,"Rust Q24 range")
        selected = logits[np.arange(len(x)),(schemas==schema).astype(int)]
        both.update(logits.astype("<i8").tobytes())
        scores.update(selected.astype("<i8").tobytes())
        routes.update(out)
        count += len(x)
        new_rows += int((schemas==schema).sum())
        tags.append(tag)
    expected = dict(packet=sha256(packet).hexdigest(),statistics=stats.hexdigest(),heads=weights.hexdigest(),
                    both=both.hexdigest(),scores=scores.hexdigest(),routes=routes.hexdigest(),
                    rows=count,new_rows=new_rows,calls=count,evaluations=count*2,peak=observed,
                    train_rows=sum(s[2] for s in sizes),test_rows=len(testing),distinct_train=len(ids),
                    heads_outside_cube=over,cube=cube,duplicate_checks=len(keys),case_merges=4*len(cases))
    return bytes(packet),dict(expected=expected,panels=sizes,order=tags,bytes=len(packet),native=NATIVE,
                              bridge=LOCK,min_rounding_gap_q24=0.5-half)


if __name__=="__main__":
    a,b,packet,report = map(Path,sys.argv[1:])
    raw,record = prepare(a,b)
    with packet.open("xb") as f:
        f.write(raw)
    with report.open("xb") as f:
        f.write(dump(record))
