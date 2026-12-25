"""Clustered, fixed, shifted and shuffled experts under a matching byte budget."""
import json
from pathlib import Path
import sys
from time import process_time_ns as now

import numpy as np

from ..suffix import counts_by_order,predictions
from ..collisions import observations
from ..data import HERE,require
from .cluster import K,train,vectors
from .online import route


def half(table,query):
    pred = predictions(counts_by_order(table),query,1)
    return .5*(pred["primary"]+pred["skip"])


def compare(rates,seed):
    bases = ("pooled","nearest","displaced","permuted")
    d = np.column_stack([rates[k]-rates["primary"] for k in bases])
    n = len(d)
    boot = np.empty((10000,len(bases)))
    rng = np.random.default_rng(seed)
    for j in range(0,len(boot),100):
        boot[j:j+100] = d[rng.integers(0,n,(100,n))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/8,1-.025/8],axis=0)
    return {k:dict(gain=float(d[:,i].mean()),bounds=[float(lo[i]),float(hi[i])],
                   passed=bool(lo[i]>0)) for i,k in enumerate(bases)}


def panel(repo,split,model):
    vocab,centers,tables,total,seen = model
    begin = now()
    query,index,group,known,last,count = observations(repo,split,seen)
    end = np.flatnonzero(last)
    size = np.diff(np.r_[-1,end])
    start = np.cumsum(size)-size
    label = group[end]
    first = np.r_[True,label[1:]!=label[:-1]]
    rank,lengths = vectors(repo,split,vocab,centers)
    require(len(rank)==len(count)==first.sum()==sum(lengths),"opening alignment")
    require(np.array_equal(np.repeat(label,size),group) and
            np.array_equal(np.repeat(known[end],size),known),"response alignment")
    read = now()
    g = half(total,query)
    q = np.column_stack([g]+[half(m,query) for m in tables[0]])
    predicted = now()
    primary,boundary,short,local = route(q,index,label,size,rank,False,True)
    short_end = now()
    full,_,all_cells,bank = route(q,index,label,size,rank,True)
    full_end = now()
    shifted = (rank[label,0]+1)%K
    uniform = .75*g+.25*q[:,1:].mean(axis=1)
    moved = bank[np.arange(len(label)),shifted+1]
    chosen = bank[np.arange(len(label)),rank[label,0]+1]
    require(np.allclose(chosen,local[:,1]) and np.allclose(bank[:,0],local[:,0]),"cost access")
    wrong = np.column_stack([g]+[half(m,query) for m in tables[1]])
    permuted,_,decoy,_ = route(wrong,index,label,size,rank,False)
    values = dict(primary=primary,pooled=bank[:,0],nearest=chosen,displaced=moved,
                  uniform=np.add.reduceat(-np.log2(uniform[index]),start),
                  boundary=boundary,full=full,permuted=permuted)
    evaluated = now()
    results,rates = {},{}
    k = known[end]
    for method,v in values.items():
        by_dialogue = np.bincount(label,weights=v)/count
        rates[method] = by_dialogue
        results[method] = dict(macro=float(by_dialogue.mean()),loss=float(v.sum()/count.sum()),
               unseen=float(v[~k].sum()/size[~k].sum()),seen=float(v[k].sum()/size[k].sum()),
               first=float(v[first].sum()/size[first].sum()),later=float(v[~first].sum()/size[~first].sum()))
    expected = json.loads((HERE/"mixer/results.json").read_bytes())["panels"][split]["metrics"]["half"]
    require(all(abs(results["pooled"][a]-expected[a])<1e-10 for a in
                ("loss","seen","unseen","macro")),"baseline")
    clusters = []
    for j in range(K):
        assigned = rank[:,0]==j
        gain = (rates["pooled"]-rates["primary"])[assigned]
        clusters.append(dict(n=len(gain),won=int((gain>0).sum()),lost=int((gain<0).sum()),
                             gain=float(gain.mean()) if len(gain) else None))
    contrast = compare(rates,24122702 if split=="dev" else 24122703)
    actual = results["primary"]
    unseen = actual["unseen"]<results["pooled"]["unseen"]
    sparse = actual["loss"]<results["full"]["loss"]+.005
    oracle = {}
    for name,c in (("short",local),("full",bank)):
        best = np.add.reduceat(c,np.flatnonzero(first),axis=0).min(axis=1)
        oracle[name] = dict(macro=float((best/count).mean()),loss=float(best.sum()/count.sum()))
    symbols = int(size.sum())
    return dict(dialogues=len(count),responses=len(size),targets=symbols,metrics=results,
                tests=contrast,unseen=unseen,within_full=sparse,groups=clusters,oracle=oracle,
                short=short,full=all_cells,decoy=decoy,
                remote={str(n):dict(requests=symbols*n,bytes=symbols*n*(5*2+257*8))
                        for n in (0,1,2,8)},
                passed=bool(unseen and sparse and all(t["passed"] for t in contrast.values()))),dict(
                    read=read-begin,all_lookup=predicted-read,primary_and_boundary=short_end-predicted,
                    full=full_end-short_end,controls=evaluated-full_end,verification=now()-evaluated)


def run(repo):
    model,trained,cpu = train(repo)
    require(json.loads((HERE/"peers/clusters.json").read_bytes())["profile"]==trained,"training drift")
    panels = {}
    for k in ("dev","test"):
        panels[k],cpu[k] = panel(repo,k,model)
    return dict(panels=panels,cpu_ns=cpu,passed=all(v["passed"] for v in panels.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
