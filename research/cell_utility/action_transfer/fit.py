"""Fit without opening either reserved split. Persist local state only under ARUN."""
import json
import os
from pathlib import Path
from time import perf_counter_ns
import numpy as np
from threadpoolctl import threadpool_info
from .events import prepare,session,active,identity
from .model import base,direct,clock,adam,predict,SEEDS
from .archive import need,split


def save(root,name,value):
    with (root/name).open("x") as f:
        print(json.dumps(value,indent=2,sort_keys=True,allow_nan=False),file=f)


def run(root):
    need(not root.exists(),"new run path required")
    root.mkdir()
    need(all(r["num_threads"]==1 for r in threadpool_info()),"use single-thread BLAS")
    train,load = clock(split,"train")
    (data,labels,excluded),features = clock(prepare,train)
    k = len(labels)
    rows = {}
    times = dict(load_ns=load,features_ns=features,activation_ns={},fit_ns={},numpy=np.__version__)
    weights = {}
    def add(key,m,ns,cost=0,steps=0):
        need(key not in rows and all(np.isfinite(a).all() for a in m),"identity")
        rows[key] = dict(shards=list(keys),classes=remap.tolist(),digest=identity(*m),
                         bytes=sum(a.nbytes for a in m),shapes=[a.shape for a in m],
                         messages=cost,bp_steps=steps)
        times["fit_ns"][key] = ns
        for i,a in enumerate(m):
            weights[key+"_"+str(i)] = a
    for n in (1,2,4,8):
        keys = tuple(range(n))
        (x,y,parts,remap),times["activation_ns"][str(n)] = clock(active,data,keys,k)
        for seed in SEEDS:
            (m,c),ns = clock(direct,x,y,parts,keys,seed,"joint")
            add("joint%d_%d"%(n,seed),m,ns,c)
    for context in (False,True):
        m,ns = clock(base,x,y,context)
        add("previous" if context else "majority",m,ns)
    for method in ("linear","random","only"):
        for seed in (SEEDS[:1] if method=="linear" else SEEDS):
            (m,c),ns = clock(direct,x,y,parts,keys,seed,method)
            add(method+str(seed),m,ns,c)
    for seed in SEEDS:
        for skip in (False,True):
            for epoch,(m,ns,t) in adam(x,y,seed,skip).items():
                add(("skip" if skip else "plain")+str(epoch)+"_"+str(seed),m,ns,steps=t)
    # Hold no removed rows in the independent reconstruction. Refit its own vocabulary.
    x0 = perf_counter_ns()
    keys = tuple(range(1,8))
    x,y,parts,remap = active(data,keys,k)
    kept = [r for r in train if session(r)[0][0]%8!=0]
    clean,vocab,_ = prepare(kept)
    u,v,ps,idx = active(clean,keys,len(vocab))
    need([labels[j] for j in remap]==vocab and len(idx)==len(vocab),"retained classes")
    need(all(np.array_equal(a,b) for a,b in ((x,u),(y,v),(parts,ps))),"clean inputs")
    retention = {}
    for seed in SEEDS:
        (m,c),ns = clock(direct,x,y,parts,keys,seed,"joint")
        add("retained_"+str(seed),m,ns,c)
        cold,_ = direct(u,v,ps,keys,seed,"joint")
        reverse,_ = direct(u,v,ps,keys[::-1],seed,"joint")
        need(identity(*m)==identity(*cold),"cold rebuild")
        retention[seed] = dict(identity=identity(*cold),reverse_error=max(
            float(abs(a-b).max()) for a,b in zip(m,reverse,strict=True)),
            reverse_changed=int((predict(x,m)!=predict(x,reverse)).sum()))
    times["retention_and_checks_ns"] = perf_counter_ns()-x0
    info = dict(total=len(train),excluded=excluded,positions=len(data["y"]),
                sessions=np.bincount(data["shard"],minlength=8).tolist(),
                class_count=k,input=identity(data["x"],data["y"],data["hashes"],data["sizes"]),
                trained=rows,retention=retention)
    save(root,"fit.json",info)
    save(root,"timing.json",times)
    save(root,"classes.local",labels)
    np.savez(root/"models.local.npz",**weights,seen=data["hashes"])
    print(info["total"],info["positions"],k,info["sessions"],len(rows),retention)


if __name__=="__main__":
    run(Path(os.environ["ARUN"])/"train")
