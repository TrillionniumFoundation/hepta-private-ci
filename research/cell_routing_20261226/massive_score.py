"""Score leaves and their parent services, preserving paired languages by source request."""
from hashlib import sha256
from pathlib import Path
import sys
import numpy as np

from massive_panel import LANG,body,digest,require
from massive_data import KEYS,FRONT,N,TOTAL,dataset
from massive_cell import (BASES,MODES,PEERS,PRIMARY,SOURCES,candidates,demonstrations,name)


def buckets(task):
    seq = np.arange(TOTAL)
    test = seq>=FRONT
    return dict(train=seq<N,dev=(N<=seq)&(seq<FRONT),seen=test&(task.peer<4),
                new=test&(task.peer>=4),test=test,unique=test&~task.repeated)


def metrics(task,pred,masks):
    success = pred==task.action
    parent = task.owner[pred]==task.owner[task.action]
    require(np.all(~success|parent),"stage order")
    def pair(idx):
        return [int(parent[idx].sum()),int(success[idx].sum())]
    return dict(pooled={k:pair(v) for k,v in masks.items()},
                test=[pair(masks["test"]&(task.peer==j)) for j in range(10)],
                dev=[pair(masks["dev"]&(task.peer==j)) for j in range(4)])


def paired(y,left,right):
    require(y.shape==left.shape==right.shape==(232,6),"paired ids")
    a = left==y
    b = right==y
    delta = a.sum(axis=1)-b.sum(axis=1)
    dist = np.bincount(delta+6,minlength=13).tolist()
    require(sum((i-6)*n for i,n in enumerate(dist))==int(a.sum()-b.sum()),"paired total")
    return dict(differences=dist,wins=int((a&~b).sum()),losses=int((b&~a).sum()),
                by_language=(a.sum(axis=0)-b.sum(axis=0)).tolist(),
                by_source=[int((delta>0).sum()),int((delta==0).sum()),int((delta<0).sum())])


def winners(summary,prefix):
    mode,base,_,_,rule = prefix
    def count(k):
        return summary[k]["pooled"]["new"][1]
    peers = [name((mode,base,p,7,rule)) for p in PEERS]
    sources = [name((mode,base,15,s,rule)) for s in SOURCES]
    best_peer,best_source = [max(rows,key=count) for rows in (peers,sources)]
    key = name(prefix)
    y = summary[key]
    score = count(key)
    per = [v[1]-single[1] for v,single in
           zip(y["test"][4:],summary[best_source]["test"][4:],strict=True)]
    return dict(key=key,best_peer=best_peer,best_source=best_source,
                gain=[score-count(best_peer),score-count(best_source)],by_language=per,
                passed=score>max(count(best_peer),count(best_source)) and min(per)>=0)


def evidence(task,bank):
    masks = buckets(task)
    hold = masks["new"]
    def aligned(a):
        return a[hold].reshape(232,6)
    controls = set()
    for mode in MODES:
        for base in BASES:
            for p,s in [(15,7),*((p,7) for p in PEERS),*((15,s) for s in SOURCES)]:
                controls.add(name((mode,base,p,s,"ridge")))
            for rule in ("bp","separate"):
                controls.add(name((mode,base,15,7,rule)))
    for base in BASES:
        for rule in ("ridge","separate","bp"):
            controls.add(name(("oracle",base,15,7,rule)))
    cache = {}
    summary = {}
    table = []
    checks = sha256()
    def add(key,n,action):
        if action is None:
            require(n==0,"unfit")
            table.append([key,n])
            checks.update(body([key,n]))
            return
        require(action.shape==(TOTAL,) and np.min(action)>=0 and np.max(action)<60,"actions")
        row = metrics(task,action,masks)
        table.append([key,n,*[row["pooled"][k][1] for k in ("dev","seen","new","unique")]])
        checks.update(body([key,n,row]))
        checks.update(action.astype(np.uint8).tobytes())
        if key in controls or key.startswith("teacher"):
            summary[key] = dict(n=n,**row)
            cache[key] = action
    for k in KEYS:
        for j,mode in enumerate(MODES):
            add("teacher_"+mode+"_"+k,0,bank[k].choices[:,j])
    for key,n,action in candidates(task,bank):
        add(key,n,action)
    demos = demonstrations(task,bank)
    training = {}
    for mode,records in demos.items():
        stats = []
        for p in (*PEERS,15):
            mask = (records.peers&p)!=0
            strengths = np.bincount(records.supporters[mask],minlength=8)
            good = records.actions[mask&(records.supporters!=0)]
            stats.append([p,int(mask.sum()),len(good),len(set(good)),strengths.tolist()])
        training[mode] = stats
    primary = name(PRIMARY)
    need = [winners(summary,(mode,base,15,7,"ridge")) for mode in MODES for base in BASES]
    labels = aligned(task.action)
    comparisons = {k:paired(labels,aligned(cache[primary]),aligned(v)) for k,v in cache.items()}
    record = dict(total=len(table),unique_names=len({r[0] for r in table}),
                  count={k:int(v.sum()) for k,v in masks.items()},locales=LANG,
                  source_order=list(KEYS),training=training,comparisons=need,
                  primary=primary,policies=checks.hexdigest(),table=digest(table),summary=summary)
    require(record["unique_names"]==record["total"]==496,"coverage")
    return {"massive_result.json":record,"massive_paired.json":comparisons,
            "massive_counts.json":table},cache


if __name__=="__main__":
    dest = Path(sys.argv[1])
    dest.mkdir()
    parts,cache = evidence(*dataset())
    for filename,data in parts.items():
        b = body(data)+b"\n"
        (dest/filename).write_bytes(b)
        print(filename,len(b),sha256(b).hexdigest())
