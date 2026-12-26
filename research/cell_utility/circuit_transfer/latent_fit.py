"""Training and calibration only. Write the score lock before evaluation."""
from itertools import product
from pathlib import Path
from fractions import Fraction as Q
import json
import sys

import numpy as np

import latent as l
from latent import check,st,K,D,TOPICS,TARGETS,SEEDS,LR,STEPS
from rolling import remap,expand

BASE = ("joint16","jointFull","pooled16","pooledFull","solo16","soloFull")


def stamp(factors):
    return [l.digest(l.quantized(x)) for x in factors]


def merge(parts):
    names = l.f.e.ORIGINAL
    names += tuple(sorted({k for p in parts for k in p.names}-set(names)))
    mapping = l.f.repair([k for p in parts for k in p.mapping])
    g = 4*np.eye(D)
    h = np.zeros((D,len(names)*2))
    for part in parts:
        take = remap(part.mapping,mapping)
        x,y = part.x,part.y
        gram,rhs = x.T@x,x.T@y
        g += gram[np.ix_(take,take)]
        for target,source in zip(np.hsplit(h,2),np.hsplit(rhs,2),strict=True):
            target += expand(part.names,names,source,take)
    return names,mapping,g,h


def controls(tape,topic):
    pieces = [l.training(tape,topic,1<<i) for i in range(4)]
    locks = {}
    for mask in (15,14,13,11,7):
        parts = [p for i,p in enumerate(pieces) if mask&(1<<i)]
        names,mapping,g,h = merge(parts)
        train = l.training(tape,topic,mask)
        a,b = l.moments(train.x,train.y)
        check(train.names==names and train.mapping==mapping and np.array_equal(a,g)
              and np.array_equal(b,h),"shard moments")
        u,v,s = l.reduce(g,h)
        left,right = l.exact(train.x,train.y)
        check(np.allclose(left@right,
                          u@v,rtol=1e-10,atol=1e-10),"joint reconstruction")
        locks[str(mask)] = dict(rows=len(train.x),symbols=len(mapping),size=len(names),
                                g=l.digest(g),h=l.digest(h),q=l.digest(l.quantized(u@v)),
                                proof=l.verification(train.x,train.y))
    return locks


def benchmarks(t):
    base = {}
    for label,(x,y) in (("joint",(t.x,t.y)),("pooled",t.pooled())):
        base[label+"16"] = l.exact(x,y)
        base[label+"Full"] = l.exact(x,y,y.shape[1])
    for j in range(2):
        x,y = t.local(j)
        base["solo16"+str(j)] = l.exact(x,y)
        base["soloFull"+str(j)] = l.exact(x,y,y.shape[1])
    a,b = base["jointFull"]
    c,d = base["pooledFull"]
    check(np.max(np.abs(sum(np.hsplit(a@b,2))-c@d))<1e-10,"ridge identity")
    return base


def step_scores(dev,uv,relu):
    all_scores = [l.measure(*v,uv,i,relu) for i,v in enumerate(dev)]
    return tuple(sum(Q(p[j][0]) for p in all_scores)/2 for j in (0,1))


def select(tape,topic,keep_weights=False):
    train = l.training(tape,topic)
    x,y = train.x,train.y
    controls_raw = benchmarks(train)
    shards = controls(tape,topic)
    target = len(x)-.99*shards["15"]["proof"]["gain"]
    dev = [l.evaluate_input(tape,topic,j,train,1) for j in (0,1)]
    report = {}
    for relu,name in ((False,"linear"),(True,"relu")):
        trials = []
        best = None
        choice = None
        for seed,lr in product(SEEDS,LR):
            runs = []
            for count,uv in l.fit(x,y,relu,seed,lr):
                errors = l.error(x,y,uv,relu)
                rates = step_scores(dev,uv,relu)
                if best is None or rates>best:
                    choice = seed,lr,count
                    best = rates
                    controls_raw[name] = uv
                runs.append([count,round(errors,7),*map(str,rates)])
            first = next((v[0] for v in runs if v[1]<=target),None)
            trials.append(dict(seed=seed,lr=lr,runs=runs,first=first))
        report[name] = dict(trials=trials,chosen=list(choice),dev=list(map(str,best)))
    weights = {k:stamp(v) for k,v in controls_raw.items()}
    receipt = dict(models=weights,shards=shards,n=len(x),outputs=y.shape[1],goal=round(target,7),
                   paths=report,training=[int((train.endpoints==i).sum()) for i in (0,1)])
    return (receipt,train,controls_raw) if keep_weights else receipt


def run(path):
    tape = st.read(path)
    check(st.identify(tape)==json.loads((l.HERE/"symbol_receipt.json").read_bytes())["public"],
          "training projection")
    return {topic:select(tape,topic) for topic in TOPICS}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
