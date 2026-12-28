"""Regenerate the public pools for a conditional support stability check."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from clinc_panel import normalized
from massive_encoder import load
from massive_panel import body,digest,require
from massive_second import encode
from pooled_source import snips
from wide_source import banking,fewshot,pin

SHOTS=(2,5,10)
DRAWS=64
SIZES={"c":(77,9222,3071),"d":(7,2000,683)}


def canonical(train,test,old):
    tr=Counter(normalized(s) for s,_ in train)
    te=Counter(normalized(s) for s,_ in test)
    def eligible(rows,local,other,skip):
        return [i for i,(s,_) in enumerate(rows)
                if i not in skip and local[normalized(s)]==1 and not other[normalized(s)]]
    return eligible(train,tr,te,set(old)),eligible(test,te,tr,set())


def pool(tag,folder):
    if tag=="c":
        names,train=banking(folder,"train")
        labels,test=banking(folder,"test")
        require(names==labels,"label order")
        names=[name.replace("_"," ") for name in names]
        old=fewshot(folder)[3]
    else:
        require(tag=="d","task")
        names,train,test=snips(folder)
        key=lambda i:sha256(f"snips-528c-balanced/{i}".encode()).digest()
        old=[i for j in range(7) for i in sorted([i for i,(_,k) in enumerate(train) if j==k],key=key)[:10]]
    xx,zz=canonical(train,test,old)
    k,n,m=SIZES[tag]
    require((len(names),len(xx),len(zz))==(k,n,m) and not set(xx)&set(old),"inventory")
    t=[train[i] for i in xx]
    e=[test[i] for i in zz]
    y=[j for s,j in t]
    v=[j for s,j in e]
    require(min(Counter(y).values())>=10 and set(y)==set(v)==set(range(k)),"classes")
    a={"x":[s for s,j in t],"z":[s for s,j in e],"p":names}
    b={"train":np.array(y,dtype=np.int64),"test":np.array(v,dtype=np.int64),
       "ids":np.array(xx,dtype=np.int64),"queries":np.array(zz,dtype=np.int64)}
    info=dict(inputs={key:digest(w) for key,w in a.items()},
              labels={key:digest(w.tolist()) for key,w in b.items()},skipped=digest(sorted(old)))
    return a,b,info


def order(tag,trial,ids,labels,k):
    """One random order per draw. Prefixes of each class are nested."""
    require(type(trial) is int and 0<=trial<DRAWS and tag in SIZES,"trial")
    require(len(set(ids.tolist()))==len(ids)==len(labels) and
            min(Counter(labels.tolist()).values())>=max(SHOTS)
            and set(labels.tolist())==set(range(k)),"pool")
    def key(i):
        return sha256(f"cell-support-528c/v1/{tag}/{trial}/{ids[i]}".encode()).digest()
    seen=Counter()
    selected={n:[] for n in SHOTS}
    for i in sorted(range(len(ids)),key=key):
        j=int(labels[i])
        seen[j]+=1
        for n in SHOTS:
            if seen[j]<=n:
                selected[n].append(i)
    return {n:np.array(s,dtype=np.int64) for n,s in selected.items()}


def run(bank,voice,model,out):
    out.mkdir()
    net,tok,versions=load(model)
    meta={}
    for tag,folder in [("c",bank),("d",voice)]:
        corpus,arrays,report=pool(tag,folder)
        report["features"]={}
        for name,strings in corpus.items():
            arr,detail=encode(strings,tok,net)
            require(arr.shape==(len(strings),384) and np.isfinite(arr).all(),"vectors")
            report["features"][name]=dict(hash=pin(arr),pieces=detail[2],n=len(arr))
            arrays[name]=arr
            print(tag,name,len(arr),detail[-1],flush=True)
        with (out/(tag+".npz")).open("xb") as f:
            np.savez(f,**arrays)
        meta[tag]=report
    with (out/"resample_source.json").open("xb") as f:
        f.write(body(dict(versions=versions,tasks=meta))+b"\n")


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
