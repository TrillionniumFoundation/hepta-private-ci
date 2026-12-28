"""Deterministic reserved inputs, separated from development. Public datasets only."""
from collections import defaultdict
from pathlib import Path
import sys
import numpy as np

from clinc_panel import DATA,extract,normalized,order as clinc_order,select
from massive_data import checked
from massive_encoder import load
from massive_panel import LANG,body,digest,order,read,require,views
from massive_second import encode
from wide_source import banking,pin


def massive(archive):
    docs=read(archive)
    meta,_=views(docs)
    english=docs[LANG[0]]
    group=defaultdict(list)
    for i,(part,domain,label,text) in english.items():
        if part=="train":
            group[label].append(i)
    pool=sorted((i for ids in group.values() for i in sorted(ids,key=order)[32:]),key=order)
    ids=pool[1068:2668]
    require(len(set(ids))==len(ids)==1600 and set(ids).isdisjoint(pool[:1068]),"new rows")
    held=set(ids)
    words=[]
    y=[]
    for i in ids:
        for lang in LANG:
            z=docs[lang][i]
            require(z[:3]==english[i][:3] and z[0]=="train" and z[-1].strip(),"parallel")
            words.append(z[-1])
            y.append(meta["actions"].index(z[2]))
    history={normalized(t[-1]) for d in docs.values() for i,t in d.items() if i not in held}
    return (words,y,ids),history


def clinc(folder):
    doc,words,cal=extract(folder)
    train=checked(folder/"data_full.json",DATA)["train"]
    y=[doc["actions"].index(label) for _,label in train]
    main,extra=select(y)
    skip=set(main)|set(extra)
    buckets=[[] for _ in range(150)]
    for i in sorted(range(len(train)),key=clinc_order):
        if i not in skip:
            buckets[y[i]].append(i)
    ids=[i for group in buckets for i in group[80:]]
    held=set(ids)
    require(len(held)==len(ids)==1152 and held.isdisjoint(skip),"remaining CLINC")
    history={normalized(t) for t in words+cal}
    history.update(normalized(t) for i,(t,_) in enumerate(train) if i not in held)
    return ([train[i][0] for i in ids],[y[i] for i in ids],ids),history


def bank(folder):
    labels,training=banking(folder,"train")
    terms,rows=banking(folder,"test")
    require(labels==terms,"categories")
    return ([s for s,k in rows],[k for s,k in rows],list(range(len(rows)))),{
        normalized(s) for s,k in training}


def make(a,b,c):
    tasks={}
    history=set()
    for label,(data,seen) in zip("abc",(massive(a),clinc(b),bank(c)),strict=True):
        tasks[label]=data
        history.update(seen)
    for label,(words,y,ids) in tasks.items():
        flags=[normalized(w) not in history for w in words]
        yield label,words,np.array(y,dtype=np.int64),np.array(flags),ids


def run(a,b,c,model,out):
    out.mkdir()
    net,tok,_=load(model)
    meta={}
    for key,words,y,flags,ids in make(a,b,c):
        print(key,len(words),int(flags.sum()),flush=True)
        z,profile=encode(words,tok,net)
        require(z.shape==(len(words),384),"shape")
        meta[key]=dict(count=len(words),clean=int(flags.sum()),unique=len(set(map(normalized,words))),
                       ids=digest(ids),words=digest(words),tokens=profile[2],features=pin(z),
                       flags=digest(flags.tolist()),labels=digest(y.tolist()),classes=len(set(y.tolist())))
        with (out/(key+".npz")).open("xb") as f:
            np.savez(f,x=z,y=y,flags=flags)
        print(key,profile[-1],flush=True)
    with (out/"wide_hold.json").open("xb") as f:
        f.write(body(meta)+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
