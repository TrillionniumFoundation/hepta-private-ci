"""Reopen the dispatch decision without changing the service winner."""
from pathlib import Path
import sys
import numpy as np

from circuit_recount import BIDS
from expand_features import properties,ridge,value,outcome
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_trial import arrays,SOURCE

METHODS=("old_adaptive","old_bp","old_vote","old_joint","all_joint","confirm",
         "recut_bid","recut_margin","recut_ridge","extend_ridge")
RANKED=METHODS[-4:]


def reference(row,y):
    def count(name):
        return outcome(row[name],y)[row["old"]].sum(0)
    a,b=count("adaptive"),count("bp")
    return np.array([max(a[0],b[0]),min(a[1],b[1]),a[2],a[3]])


def candidates(row,risk):
    return dict(recut_bid=row["bid"],recut_margin=row["margin"],
                recut_ridge=risk,extend_ridge=risk)


def choose(events,reference,score,force):
    # Optimize over complete tie groups, permitting zero new admissions.
    kept=events[force].sum(0)
    free=np.flatnonzero(~force)
    order=free[np.argsort(-score[free],kind="stable")]
    seq=score[order]
    last=np.flatnonzero(np.r_[seq[1:]!=seq[:-1],True]) if len(seq) else []
    sums=events[order].cumsum(0)+kept
    key=None
    cut=None
    ok=False
    for idx in [-1,*last]:
        v=sums[idx] if idx>=0 else kept
        if np.any(v[1:]>reference[1:]):
            continue
        k=(int(v[0]),-int(v[3]),-int(v[2]),-int(v[1]),-int(idx))
        if key is None or k>key:
            cut=float(seq[idx]) if idx>=0 else None
            key=k
            ok=True
    # Forced admissions may make this infeasible. Keep the forced set,
    # mark the development failure and make no extra admissions.
    return dict(cut=cut,feasible=ok)


def votes(row,policy,params):
    old=row["old"]
    all_in=np.ones_like(old)
    confirmed=(row["local"]>=3)&(row["global_count"]>=3)
    actions=dict(old_adaptive=(old,row["adaptive"]),old_bp=(old,row["bp"]),
                 old_vote=(old,row["vote"]),old_joint=(old,row["merged"]),
                 all_joint=(all_in,row["merged"]),confirm=(old|confirmed,row["merged"]))
    for name,z in candidates(row,value(row,params)).items():
        take=policy[name]["cut"]
        gate=z>=take if take is not None else np.zeros_like(old)
        if name=="extend_ridge":
            gate|=old
        actions[name]=gate,row["merged"]
    return actions


def fit(table,truth):
    rules=[]
    models=[]
    for j,(row,y) in enumerate(zip(table,truth,strict=True)):
        params=ridge(table,truth,j)
        risk=value(row,params)
        r=reference(row,y)
        observed=outcome(row["merged"],y)
        options={}
        for name,z in candidates(row,risk).items():
            force=row["old"] if name=="extend_ridge" else np.zeros_like(row["old"])
            options[name]=choose(observed,r,z,force)
        options["fit"]=digest(params)
        rules.append(options)
        models.append(params)
    return rules,models


def assess(table,truth,rules,models,n):
    report=[]
    owners={m:np.zeros(n,dtype=np.int64) for m in METHODS}
    for j,(row,y,policy,params) in enumerate(zip(table,truth,rules,models,strict=True)):
        require(digest(params)==policy["fit"],"model")
        r=reference(row,y)
        known=y>=0
        possible=(row["all_answers"]==y[:,None])&known[:,None]
        added=~row["old"]
        upper=[int((a&known).sum()) for a in (row["old"],np.ones_like(known))]
        union=[int((possible[:,:k].any(1)&gate).sum())
               for k in (4,8) for gate in (row["old"],np.ones_like(known))]
        result={}
        for name,(gate,a) in votes(row,policy,params).items():
            require(np.all((a>=0)&(a<15)) and gate.dtype==bool,"action")
            owners[name][row["ids"][gate]]+=1
            obs=outcome(a,y)
            v=obs[gate].sum(0)
            delta=v-r
            off=gate&added
            drop=~gate&~added
            result[name]=dict(total=v.tolist(),delta=delta.tolist(),added=obs[off].sum(0).tolist(),
                              removed=obs[drop].sum(0).tolist(),replaced=int(drop.sum()),
                              lost_old_adaptive=int(np.sum(drop&(row["adaptive"]==y))),
                              retained_losses=int(np.sum(gate&~added&(row["adaptive"]==y)&(a!=y))),
                              retained_gains=int(np.sum(gate&~added&(row["adaptive"]!=y)&(a==y))),
                              strict=bool(delta[0]>0 and (delta[1:]<=0).all()),
                              picks=digest(np.column_stack((row["ids"][gate],a[gate])).tolist()))
        report.append(dict(service=j,ref=r.tolist(),eligible=len(y),known=upper,ceiling=union,results=result))
    summary={}
    for name in METHODS:
        require(owners[name].max()<=1,"duplicate")
        rows=[s["results"][name] for s in report]
        totals={k:np.sum([r[k] for r in rows],axis=0).tolist() for k in ("total","added","removed")}
        require(sum(totals["total"])==int(owners[name].sum()),"accounting")
        counts={k:sum(r[k] for r in rows) for k in ("strict","lost_old_adaptive","retained_losses","retained_gains")}
        summary[name]=dict(**totals,**counts,accepted=int(owners[name].sum()),
            hit_wins=sum(r["delta"][0]>0 for r in rows),
            violations=[sum(r["delta"][j]>0 for r in rows) for j in range(1,4)])
    return dict(services=report,summary=summary,
                required=sum(row["ref"][0]+1 for row in report),total=n,
                eligible=sum(len(r["ids"]) for r in table))


def main(folder,settings,prior,stage,*extra):
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bids=checked(Path(prior)/"circuit_bid.json",BIDS)
    data=arrays(Path(folder),"freeze")
    dev,truth=properties(data,menus,bids,True)
    rules,params=fit(dev,truth)
    prior=dict(source=SOURCE,menus=FROZEN,bids=BIDS,rules=rules,
               dev=assess(dev,truth,rules,params,len(data["val"])))
    if stage=="freeze" and not extra:
        return prior
    require(stage=="score" and len(extra)==2 and
            checked(Path(extra[0]),extra[1])==prior,"changed settings")
    dataset=arrays(Path(folder),"score")
    require(dataset["keep"].all(),"panel")
    test,labels=properties(dataset,menus,bids,False)
    result=assess(test,labels,rules,params,len(dataset["test"]))
    require(result["required"]==976 and [result["summary"][k]["total"][0] for k in METHODS[:3]]
            ==[963,956,966],"anchors")
    return dict(frozen=extra[1],test=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*sys.argv[1:]))+b"\n")
