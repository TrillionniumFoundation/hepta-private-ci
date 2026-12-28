"""Score the historical test tasks without including source or reward in an expert."""
import json
from pathlib import Path
import sys
import numpy as np
from .fit import fit,pack,collect,require,DOMAINS,SOURCES,HERE
from ..peers.study import half
from ..peers.online import logpath


def mix(p,group,size,weights):
    l = np.add.reduceat(-np.log(p),np.cumsum(size)-size,axis=0)
    init = np.broadcast_to(weights,(int(group.max())+1,len(weights)))
    costs,_,check = logpath(l,init,group)
    return costs/np.log(2),check,l/np.log(2)


def bootstrap(rates,source,seed):
    keys = ("pooled","permuted") if source=="o4" else ("pooled",)
    delta = np.column_stack([rates[k]-rates["primary"] for k in keys])
    n = len(delta)
    boot = np.empty((10000,len(keys)))
    rng = np.random.default_rng(seed)
    for i in range(0,len(boot),100):
        boot[i:i+100] = delta[rng.integers(0,n,(100,n))].mean(axis=1)
    lo,hi = np.quantile(boot,[.025/8,1-.025/8],axis=0)
    return {name:dict(mean=float(delta[:,i].mean()),interval=[float(lo[i]),float(hi[i])],
        passed=bool(lo[i]>0 if source=="o4" else lo[i]>-.01)) for i,name in enumerate(keys)}


def predict(model,query,group,size):
    pooled,clean,control,seen = model
    keys,inv = np.unique(query,return_inverse=True)
    inv = inv.ravel()
    g,b,c,s,t = [half(m,keys)[inv] for m in (pooled,*clean,*control)]
    p = np.column_stack([g,.75*g+.25*b,.75*g+.25*c])
    q = np.column_stack([g,.75*g+.25*s,.75*g+.25*t])
    w = np.array([.5,.25,.25])
    main,check,a = mix(p,group,size,w)
    sham,_,_ = mix(q,group,size,w)
    prior,_,u = mix(np.c_[b,c],group,size,[.5,.5])
    fixed = np.add.reduceat(-np.log2(p@w),np.cumsum(size)-size)
    return dict(primary=main,permuted=sham,pooled=a[:,0],gpt=u[:,0],claude=u[:,1],
                gpt_mix=a[:,1],claude_mix=a[:,2],fixed=fixed,pair=prior),check,a


def mean(cost,n,mask):
    return float(cost[mask].sum()/n[mask].sum()) if mask.any() else None


def panel(repo,domain,source,model,seed):
    replies = collect(repo,domain,source,False)
    query,p = pack(replies.content)
    values,guard,a = predict(model,query,p.group,p.size)
    group = replies.group[p.group]
    first = np.r_[True,p.group[1:]!=p.group[:-1]]
    seen = np.array([v in model[3] for v in p.strings])
    denom = np.bincount(group,weights=p.size,minlength=replies.groups)
    active = denom>0
    require(active.sum()==replies.coverage["active_tasks"],"task coverage")
    stats,rates = {},{}
    for k,v in values.items():
        numer = np.bincount(group,weights=v,minlength=replies.groups)
        rates[k] = numer[active]/denom[active]
        stats[k] = dict(task=float(rates[k].mean()),loss=float(v.sum()/p.size.sum()),
            first=mean(v,p.size,first),later=mean(v,p.size,~first),unseen=mean(v,p.size,~seen),
            seen=mean(v,p.size,seen))
    for k,s in stats.items():
        diff = rates[k]-rates["primary"]
        s.update(wins_for_primary=int((diff>0).sum()),losses_for_primary=int((diff<0).sum()),
                 ties=int((diff==0).sum()))
    best = np.add.reduceat(a,np.flatnonzero(first),axis=0).min(axis=1)
    tests = bootstrap(rates,source,seed)
    unseen = stats["primary"]["unseen"] is not None and stats["primary"]["unseen"]<stats["pooled"]["unseen"]
    return dict(coverage=replies.coverage,targets=int(len(query)),seen_responses=int(seen.sum()),
                seen_targets=int(p.size[seen].sum()),oracle=float(best.sum()/len(query)),
                guard=guard,tests=tests,metrics=stats,unseen=unseen,
                passed=all(t["passed"] for t in tests.values()) and (source!="o4" or unseen))


def run(repo):
    lock = json.loads((HERE/"profile.json").read_bytes())
    out = {}
    for i,d in enumerate(DOMAINS):
        model,summary = fit(repo,d)
        require(summary==lock[d],"training profile")
        for j,s in enumerate(SOURCES):
            out[d+"_"+s] = panel(repo,d,s,model,24122706+3*i+j)
    return dict(panels=out,passed=all(t["passed"] for t in out.values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
