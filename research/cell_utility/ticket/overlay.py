"""Joint legacy and novel trace feasibility under one globally shared threshold."""
from pathlib import Path
import json
import sys

import numpy as np
from threadpoolctl import threadpool_limits
from .guard import (api,fit,load,dataset,panel_data,HERE,SEEDS,need,measured,
                    FIRST,K,bp,extract,group,summarize,digest)


def constraints(data,q):
    y,p,o = data
    need(q.shape==(len(y),K-FIRST) and np.isfinite(q).all())
    need(np.all((0<=p)&(p<FIRST)) and np.all((0<=y)&(y<K)))
    need(o[0]==0 and o[-1]==len(y) and np.all(np.diff(o)>0))
    j = q.argmax(axis=1)+FIRST
    v = q.max(axis=1)
    new = y>=FIRST
    def any_hit(z):
        return np.logical_or.reduceat(z,o[:-1])
    old_miss = any_hit(~new & (p!=y))
    new_miss = any_hit(new & (j!=y))
    mixed = any_hit(new)
    l = np.maximum.reduceat(np.where(new,-np.inf,v),o[:-1])
    r = np.minimum.reduceat(np.where(new,v,np.inf),o[:-1])
    return j,v,old_miss,new_miss,mixed,l,r


def encode(t):
    return "-inf" if t==-np.inf else float(t)


def solve(c):
    _,v,a,b,m,l,r = c
    ok = ~(a|b)
    valid = ok&(l<r)
    cuts = np.unique(np.r_[-np.inf,v])
    def sweep(take):
        i = np.searchsorted(cuts,l[take])
        j = np.searchsorted(cuts,r[take])
        return np.cumsum(np.bincount(i,minlength=len(cuts)+1)-np.bincount(j,minlength=len(cuts)+1))[:-1]
    legacy = sweep(valid&~m)
    new = sweep(valid&m)
    cap = int((~m).sum())//100
    feasible = np.flatnonzero(legacy >= int((ok&~m).sum())-cap)
    need(len(feasible)>0 and legacy[-1]==(ok&~m).sum() and new[-1]==0)
    index = feasible[np.lexsort((feasible,new[feasible],(new+legacy)[feasible]))[-1]]
    return dict(cut=encode(cuts[index]),budget=cap,maximum_mixed=int(new[feasible].max()),
                total=int((new+legacy)[index]),mixed=int(new[index]),retained=int(legacy[index]),
                unconstrained_total=int((new+legacy).max()))


def evaluate(data,c,cut):
    y,p,o = data
    j,v,a,b,m,l,r = c
    t = -np.inf if cut=="-inf" else cut
    x = np.where(v>t,j,p)
    u = group(y,x,o)
    need(np.array_equal(u[:,0],~(a|b)&(l<=t)&(t<r)))
    good = ~(a|b)&m
    success = good&(l<=t)&(t<r)
    counts = dict(old_only=int((a&~b&m).sum()),new_only=int((~a&b&m).sum()),
                  both=int((a&b&m).sum()),neither=int(good.sum()))
    reasons = dict(impossible=int((good&(l>=r)).sum()),
                   excess=int((good&(l<r)&(l>t)).sum()),
                   missed=int((good&(l<r)&(r<=t)).sum()),
                   correct=int(success.sum()))
    need(sum(counts.values())==int(m.sum()) and sum(reasons.values())==counts["neither"])
    return dict(cut=cut,splits=counts,feasible=reasons,
                legacy=summarize(u[~m]),mixed=summarize(u[m]),all=summarize(u),
                lost=int((~a&~m).sum()-u[~m,0].sum()),
                correct=[int(((x==k)&(y==k)).sum()) for k in range(FIRST,K)],
                false=[int(((x==k)&(y!=k)).sum()) for k in range(FIRST,K)])


def logits(panel,start,b,w,mode,wide):
    a = []
    for i,((x,y,o),mask) in enumerate(panel,start):
        values = extract(b,x,mode,wide.get(i))@w
        a.append(values[np.repeat(mask,np.diff(o))])
    return np.vstack(a)


def one(root,lib,do_test):
    prior,blocks,panels = dataset(root)
    wide = {i:load(root,i)[0] for i in range(8,20 if do_test else 16)}
    ref = json.loads((HERE/"guard.json").read_bytes())
    pins = json.loads((HERE/"overlay_lock.json").read_bytes()) if do_test else {}
    results = {}
    for seed in SEEDS:
        key = str(seed)
        results[key] = {}
        base = bp(prior,seed)
        b,_ = base
        panel = panels[16] if do_test else panels[14]+panels[15]
        data = panel_data(panel,base)
        for mode in ("latent","raw","both","wide"):
            w,mu,sd,rec = fit(mode,b,blocks,panels,wide,lib)
            expected = ref[key]["models"][mode]
            need(rec["digest"]==expected["digest"])
            q = logits(panel,16 if do_test else 14,b,w,mode,wide)
            for name,z in (("raw",q),("scaled",(q-mu)/sd)):
                tag = mode+"_"+name
                c = constraints(data,z)
                solution = solve(c)
                best = evaluate(data,c,solution["cut"])
                need(best["all"]["complete"]==solution["total"] and best["lost"]<=solution["budget"])
                original = evaluate(data,c,rec["cuts"][name][2])
                item = dict(best=solution,at_best=best,previous=original)
                if do_test:
                    need(original["all"]==expected["scores"][name]["actual"]["2"]["all"])
                    frozen = pins[key][tag]["best"]["cut"]
                    item["held"] = evaluate(data,c,frozen)
                results[key][tag] = item
        print("reproduced",seed,file=sys.stderr,flush=True)
    return results


if __name__=="__main__":
    need(sys.argv[3] in ("fit","score"))
    with threadpool_limits(limits=1):
        result,time = measured(lambda:one(Path(sys.argv[1]),api(Path(sys.argv[2])),sys.argv[3]=="score"))
    print(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False))
    print(time,file=sys.stderr)
