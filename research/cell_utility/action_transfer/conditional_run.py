"""Exposed-panel mechanism test. Neither fitting nor comparison calls the dev partition."""
from pathlib import Path
import json
import os
import numpy as np
from threadpoolctl import threadpool_info
from .archive import split,need
from .events import frame,active,prepare,identity,session
from .fit import save
from .score import count
from .model import clock,SEEDS
from .conditional import fit,choose


def evaluate(data,m,k,rule):
    n = len(data["sizes"])
    y = data["y"]
    starts = np.cumsum(data["sizes"])-data["sizes"]
    prev = np.full(n,k)
    actual = prev.copy()
    good = np.ones(n,bool)
    possible = good.copy()
    out = np.full(len(y),-1,np.int32)
    teacher = out.copy()
    for i in range(max(data["sizes"])):
        ix = np.where(data["sizes"]>i)[0]
        rows = starts[ix]+i
        pos = np.full(len(ix),i)
        def call(v):
            return choose(frame(data["x"][rows],pos,v[ix],k),m,rule)
        pick,_ = call(prev)
        forced,top = call(actual)
        need(np.all((pick==forced)|~good[ix]),"first error")
        good[ix] &= pick==y[rows]
        possible[ix] &= (y[rows]==0)|(top==y[rows])
        prev[ix] = pick
        actual[ix] = np.where(y[rows]<0,k+1,y[rows])
        out[rows],teacher[rows] = pick,forced
    mask = np.ones(n,bool)
    free = count(data,out,mask,k)
    forced = count(data,teacher,mask,k)
    need(free["complete"]==forced["complete"]==sum(good)<=sum(possible),"bounds")
    return dict(free=free,forced=forced,rank_ceiling=int(sum(possible)))


def compare(a,b,x):
    return dict(delta=max(float(abs(i-j).max()) for i,j in zip(a,b,strict=True)),
                changed=int((choose(x,a,"main")[0]!=choose(x,b,"main")[0]).sum()),
                identical=identity(*a)==identity(*b))


def run(root):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"single thread")
    raw = split("train")
    a,classes,_ = prepare(raw)
    k = len(classes)
    full = list(range(8))
    x,y,g,ids = active(a,full,k)
    lock = json.loads((root/"train/lock.json").read_bytes())
    need(identity(a["x"],a["y"],a["hashes"],a["sizes"])==lock["input"],"fixed training")
    args = x,y,g,full
    models,rows,ns = {},{},{}
    for seed in SEEDS:
        for kind in ("main","same","combined","linear"):
            if kind=="linear" and seed!=41:
                continue
            name = kind+str(seed)
            (m,c),ns[name] = clock(fit,*args,seed,kind)
            models[name] = m
            rows[name] = dict(digest=identity(*m),cost=c)
            if kind=="main":
                back,_ = fit(x,y,g,full[::-1],seed,kind)
                rows[name]["reverse"] = compare(m,back,x)
                need(rows[name]["reverse"]["delta"]<1e-8,"merge tolerance")
                for extra in ("gate","sqrt"):
                    models[extra+str(seed)] = m
            if kind=="same":
                with np.load(root/"train/models.local.npz",allow_pickle=False) as saved:
                    b = saved["joint8_"+str(seed)+"_0"]
                    need(np.array_equal(m[0],b),"unchanged directions")
    keep = full[1:]
    u,v,r,remap = active(a,keep,k)
    filtered = [d for d in raw if session(d)[0][0]%8]
    data,vocab,_ = prepare(filtered)
    ca,cb,cg,idx = active(data,keep,len(vocab))
    need([classes[j] for j in remap]==vocab and len(idx)==len(vocab),"class identity")
    for seed in SEEDS:
        first,_ = fit(u,v,r,keep,seed,"main")
        cold,_ = fit(ca,cb,cg,keep,seed,"main")
        match = compare(first,cold,u)
        need(match["identical"],"retained rebuild")
        rows["main"+str(seed)]["retained"] = match
    test,_,_ = prepare(split("test"),classes)
    old = json.loads((root/"test.json").read_bytes())
    need(identity(test["x"],test["y"],test["hashes"],test["sizes"])==old["holdout"],"test pin")
    scores = {}
    for name,m in models.items():
        rule = next((n for n in ("gate","sqrt","combined") if name.startswith(n)),"main")
        scores[name] = evaluate(test,m,k,rule)
    cert = json.loads((root/"oracle.json").read_bytes())["rows"]
    oldm = old["groups"]["all"]["models"]
    gates = {}
    for seed in map(str,SEEDS):
        b = cert["joint8_"+seed]
        h = scores["main"+seed]
        a = h["free"]
        end = [oldm[n+"8_"+seed]["free"] for n in ("plain","skip")]
        gates[seed] = dict(improves_rank=h["rank_ceiling"]>b["nonempty_rank_bound"],
                           improves_complete=a["complete"]>b["original"],
                           bp_quality=all(a["complete"]>j["complete"] and a["hits"]>=j["hits"]
                                          and a["false_call"]<=j["false_call"] for j in end))
    save(root,"conditional.json",dict(models=rows,scores=scores,gates=gates,exposed=True))
    save(root,"conditional_ns.json",ns)
    print(gates)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
