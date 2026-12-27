"""Evaluate the frozen ABCD models with both own state and teacher-forced state."""
from hashlib import sha256
from pathlib import Path
import json
import os
import numpy as np
from threadpoolctl import threadpool_info
from .events import frame,identity,prepare
from .model import predict,clock
from .archive import need,split
from .fit import save


def unique(data,train):
    used = set(v.tobytes() for v in train)
    prior = frozenset(used)
    keep = []
    for key in data["hashes"]:
        token = key.tobytes()
        keep.append(token not in used)
        used.add(token)
    return np.array(keep,dtype=bool),sum(v.tobytes() in prior for v in data["hashes"])


def rollout(data,model,ids,all_k):
    sizes = data["sizes"]
    n = len(sizes)
    start = np.cumsum(sizes)-sizes
    k = len(ids)
    inv = np.full(all_k+1,k+1,np.int32)
    inv[ids] = np.arange(k)
    prev = np.full(n,k,dtype=np.int32)
    teacher = prev.copy()
    live = np.ones(n,dtype=bool)
    out = np.full(len(data["y"]),-2,np.int32)
    forced = out.copy()
    for j in range(max(sizes)):
        z = np.flatnonzero(sizes>j)
        idx = start[z]+j
        u = data["x"][idx]
        pos = np.full(len(z),j)
        new = predict(frame(u,pos,prev[z],k),model)
        alt = predict(frame(u,pos,teacher[z],k),model)
        need(np.array_equal(new[live[z]],alt[live[z]]),"prefix")
        prev[z] = new
        teacher[z] = inv[data["y"][idx]]
        out[idx] = ids[new]
        forced[idx] = ids[alt]
        live[z] &= out[idx]==data["y"][idx]
    need(min(out)>=0 and min(forced)>=0,"all decisions")
    return out,forced


def count(data,guess,mask,k):
    y = data["y"]
    use = np.repeat(mask,data["sizes"])
    right = y==guess
    complete = np.logical_and.reduceat(right,np.cumsum(data["sizes"])-data["sizes"])
    gold = np.where(y<0,k,y)
    hist = lambda take: np.bincount(gold[take&use],minlength=k+1).tolist()
    return dict(complete=int(complete[mask].sum()),correct=int(right[use].sum()),
                hits=int((right&(y!=0)&use).sum()),false_call=int(((guess!=0)&(y==0)&use).sum()),
                wrong_call=int((~right&(guess!=0)&(y!=0)&use).sum()),by_class=hist(right),
                prediction=identity(guess[use]))


def evaluate(train,fit):
    meta = json.loads((train/"lock.json").read_bytes())
    label_bytes = (train/"classes.local").read_bytes()
    labels = json.loads(label_bytes)
    k = len(labels)
    with np.load(train/"models.local.npz",allow_pickle=False) as pack:
        seen = pack["seen"]
        need(identity(seen)==meta['seen'] and sha256(label_bytes).hexdigest()==meta['label_identity'],"input pin")
        models = {}
        for name,rec in meta["trained"].items():
            m = tuple(pack[name+"_"+str(i)] for i in range(len(rec["shapes"])))
            need(identity(*m)==rec["digest"],"parameter identity")
            models[name] = m
    source,load_ns = clock(split,"test")
    (data,_,excluded),features_ns = clock(prepare,source,labels)
    keep,overlap = unique(data,seen)
    timing = dict(load_ns=load_ns,features_ns=features_ns,both_ns={})
    scores = dict(total=len(source),excluded=excluded,overlap=overlap,
                  holdout=identity(data["x"],data["y"],data["hashes"],data["sizes"]),
                  fit=fit,groups={})
    masks = {"all":np.ones_like(keep),"primary":keep}
    for key,mask in masks.items():
        y = data["y"][np.repeat(mask,data["sizes"])]
        scores["groups"][key] = dict(episodes=int(mask.sum()),positions=len(y),
            by_class=np.bincount(np.where(y<0,k,y),minlength=k+1).tolist(),
            calls=int((y!=0).sum()),unknown=int((y<0).sum()),models={})
    for name,m in models.items():
        ids = np.array(meta["trained"][name]["classes"])
        (out,forced),ns = clock(rollout,data,m,ids,k)
        timing["both_ns"][name] = ns
        for key,mask in masks.items():
            free = count(data,out,mask,k)
            given = count(data,forced,mask,k)
            need(free["complete"]==given["complete"],"first error")
            scores["groups"][key]["models"][name] = dict(free=free,given=given)
    return scores,timing


def main(expected):
    root = Path(os.environ["ARUN"])
    train = root/"train"
    need(all(t["num_threads"]==1 for t in threadpool_info()),"BLAS")
    need(sha256((train/"lock.json").read_bytes()).hexdigest()==expected,"match the freeze")
    scores,times = evaluate(train,expected)
    save(root,"test.json",scores)
    save(root,"eval_cost.json",times)


if __name__=="__main__":
    import sys
    main(sys.argv[1])
