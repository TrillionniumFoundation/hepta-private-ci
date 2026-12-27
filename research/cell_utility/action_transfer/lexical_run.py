"""One pass for all event counts. Training and reconstruction have separate timers."""
from pathlib import Path
import os
import json
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need,split
from .events import identity,prepare
from .model import clock
from .score import count,unique
from .lexical import encode,layout,collect
from .fit import save

RULES = {
    "main": ((.55,.25,.20),True),
    "no_history": ((.55,.25,0),True),
    "transitions": ((0,0,0),True),
    "current": ((.55,.25,0),False),
    "history": ((0,0,.20),False),
    "half": ((.275,.125,.10),True),
    "double": ((1.1,.50,.40),True)
}


def read(root,name,labels,pin):
    rows,load = clock(split,name)
    (old,_,_),check = clock(prepare,rows,labels)
    need(identity(old["x"],old["y"],old["hashes"],old["sizes"])==pin,"source")
    data,ns = clock(encode,rows,labels)
    for key in ("y","hashes","sizes","shard"):
        need(np.array_equal(data[key],old[key]),key)
    return data,dict(load=load,old_check=check,encode=ns)


def coverage(z,seen):
    x,width = z[:2]
    total = np.bincount(x.indices,minlength=sum(width))
    result = []
    for u,t in zip(np.split(seen,np.cumsum(width)[:-1]),np.split(total,np.cumsum(width)[:-1]),strict=True):
        result.append([len(u),int(u.sum()),int((t>0).sum()),int((u&(t>0)).sum()),
                       int(t.sum()),int(t[~u].sum())])
    return result


def replay(data,z,w,rule):
    x,width,y,prev,t,_ = z
    scale,transition = rule
    gain,logc,prior,_ = w
    bias = logc if transition else prior
    k = gain.shape[1]
    groups = np.repeat(scale,width)
    evidence = x@(gain*groups[:,None]) if np.any(groups) else np.zeros((len(y),k))
    teacher = bias[t,prev]+evidence
    given = teacher.argmax(axis=1).astype(np.int32)
    sizes = data["sizes"]
    offsets = sizes.cumsum()-sizes
    state = np.full(len(sizes),k,np.int32)
    free = np.full(len(y),-1,np.int32)
    alive = np.ones(len(sizes),bool)
    for j in range(max(sizes)):
        take = np.flatnonzero(sizes>j)
        ix = offsets[take]+j
        score = bias[t[ix],state[take]]+evidence[ix]
        free[ix] = score.argmax(axis=1)
        need(np.all(~alive[take]|(free[ix]==given[ix])),"prefix")
        alive[take] &= free[ix]==y[ix]
        state[take] = free[ix]
    need(np.all(free>=0),"all rows")
    ranked = np.logical_and.reduceat((y==0)|(teacher[:,1:].argmax(axis=1)+1==y),offsets)
    mask = np.ones(len(sizes),bool)
    a,b = (count(data,v,mask,k) for v in (free,given))
    need(a["complete"]==b["complete"]==sum(alive)<=sum(ranked),"first error and rank")
    return dict(free=a,given=b,rank=int(ranked.sum()))


def run(root):
    need(all(r["num_threads"]==1 for r in threadpool_info()),"threads")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    lock = json.loads((root/"train"/"lock.json").read_bytes())
    import hashlib
    need(hashlib.sha256((root/"train"/"classes.local").read_bytes()).hexdigest()==lock["label_identity"],"classes")
    old = json.loads((root/"test.json").read_bytes())
    train,a = read(root,"train",labels,lock["input"])
    test,b = read(root,"test",labels,old["holdout"])
    mask,overlap = unique(test,train["hashes"])
    need(all(mask) and not overlap,"panel")
    need(min(test["y"])>=0 and k==31,"classes")
    ref = old["groups"]["all"]["models"]
    bp = {key:r["free"] for key,r in ref.items() if key.startswith(("plain8_","skip8_"))}
    need(len(bp)==6,"all baselines")
    receipt = dict(train=lock["input"],test=old["holdout"],rows={})
    ns = dict(train=a,test=b)
    for narrow in (False,True):
        key = "narrow" if narrow else "full"
        z,tr = clock(layout,train,k,narrow)
        v,te = clock(layout,test,k,narrow)
        w,r,fit = collect(z,k)
        times = ns[key] = dict(train_layout=tr,test_layout=te,collect=fit,both={})
        r.update(coverage=coverage(v,w[-1]),persistent=sum(p.nbytes for p in w[:2]),scores={})
        receipt["rows"][key] = r
        for name,rule in RULES.items():
            if narrow and name!="main":
                continue
            s,times["both"][name] = clock(replay,test,v,w,rule)
            r["scores"][name] = s
            g = s["free"]
            s["gate"] = dict(more=all(g["complete"]>u["complete"] for u in bp.values()),
                             hits=all(g["hits"]>=u["hits"] for u in bp.values()),
                             false=all(g["false_call"]<=u["false_call"] for u in bp.values()))
            print(key,name,s["rank"],*[g[d] for d in ("complete","hits","false_call","correct")],s["gate"])
    save(root,"lexical.json",receipt)
    save(root,"lexical_ns.json",ns)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
