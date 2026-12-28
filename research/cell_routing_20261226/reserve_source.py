"""Disjoint ends of the public CLINC150 reserve. No model selection or scoring."""
from collections import Counter
from pathlib import Path
import sys

import numpy as np

from clinc_panel import DATA,REV,extract,normalized,order,select
from massive_data import checked
from massive_encoder import VERSION,load
from massive_panel import body,digest,require
from massive_second import encode
from wide_source import pin


def reserve(y):
    main,extra=select(y)
    skip=set(main+extra)
    bins=[[] for _ in range(150)]
    for i in sorted(range(len(y)),key=order):
        if i not in skip:
            bins[y[i]].append(i)
    require(min(map(len,bins))>=80,"overlap with prior reserve")
    prior=[i for g in bins for i in g[:80]]
    tail=[i for g in bins for i in g[80:]]
    require(len(tail)==1152 and len(prior)==12000 and
            len(set(tail+prior+main+extra))==15000,"disjoint indices")
    return main,extra,prior,tail


def unique(history,current):
    seen={normalized(v) for v in history}
    counts=Counter(map(normalized,current))
    return np.array([normalized(t) not in seen and counts[normalized(t)]==1
                     for t in current],bool)


def prepare(src):
    panel,used,cal=extract(src)
    raw=checked(src/"data_full.json",DATA)
    names=panel["actions"]
    y=[names.index(v) for _,v in raw["train"]]
    main,extra,prior,tail=reserve(y)
    train=[raw["train"][i][0] for i in main]
    require(train==used[:len(train)] and cal==[raw["train"][i][0] for i in extra],"selection")
    require(all(len(raw[a])==100 and all(v=="oos" for _,v in raw[a])
                for a in ("oos_train","oos_val")),"unknown sets")
    dev=[t for t,v in raw["val"]+raw["oos_train"]]
    test=[raw["train"][i][0] for i in tail]+[t for t,v in raw["oos_val"]]
    history=used+cal+[raw["train"][i][0] for i in prior]+dev
    labels=[y[i] for i in main]
    require(labels==panel["labels"][0],"support")
    groups={s:i for i,s in enumerate(sorted(set(map(normalized,train))))}
    keep=unique(history,test)
    arrays=dict(y=np.array(labels,np.int64),val=np.array(panel["labels"][1]+[-1]*100,np.int64),
                test=np.array([y[i] for i in tail]+[-1]*100,np.int64),keep=keep,
                group=np.array([groups[normalized(t)] for t in train],np.int64),
                menu=np.array(panel["menu"],np.int64))
    meta=dict(main=digest(main),extra=digest(extra),prior=digest(prior),tail=digest(tail),
              retained=[int(keep[:-100].sum()),int(keep[-100:].sum())],
              sizes=[sum(y[i] in g for i in tail) for g in panel["menu"]])
    return dict(x=train,p=[s.replace("_"," ").lower() for s in names],v=dev,z=test),arrays,meta


def run(src,model,out):
    words,arrays,meta=prepare(src)
    print(meta,flush=True)
    out.mkdir()
    net,tok,versions=load(model)
    cert=dict(data=DATA,revision=REV,encoder=VERSION,versions=versions,selection=meta,
              labels={k:digest(v.tolist()) for k,v in arrays.items()},features={})
    for k,texts in words.items():
        a,profile=encode(texts,tok,net)
        require(a.shape==(len(texts),384) and np.isfinite(a).all(),"feature")
        cert["features"][k]=dict(n=len(texts),text=digest(texts),vectors=pin(a),pieces=profile[2])
        arrays[k]=a
        print(k,len(texts),profile[-1],flush=True)
    with (out/"arrays.npz").open("xb") as f:
        np.savez(f,**arrays)
    with (out/"source.json").open("xb") as f:
        f.write(body(cert)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
