"""Retrospective upper bounds at two separate error budgets. Never deploy oracle cuts."""
from pathlib import Path
import sys

import numpy as np

from hint_replay import SOURCE,SCORES,gate,models
from massive_data import checked
from massive_panel import body,digest,require
from pooled_replay import center,scale
from wide_source import pin


def nearest(u,y,x,k):
    s=x@u.T
    return np.stack([s[:,y==j].max(axis=1) for j in range(k)],axis=1)


def scores(q):
    raw,y,p,z=(q[t] for t in ("x","y","p","z"))
    u,p,x=center(raw,p,z)
    k=len(p)
    proto=scale(p+np.array([u[y==j].sum(axis=0) for j in range(k)]))
    known=nearest(u,y,x,k)
    mean=x@proto.T
    fields={"original":(z/np.linalg.norm(z,axis=1,keepdims=True)
                      @(raw/np.linalg.norm(raw,axis=1,keepdims=True)).T).max(axis=1)}
    for label,a in (("match",known),("mean",mean),("blend",.5*(known+mean))):
        second,first=np.sort(a,axis=1)[:,-2:].T
        fields[label]=first
        fields[label+"_gap"]=first-second
        fields[label+"_half"]=first-.5*second
    return fields


def counts(y,action,passed):
    inside=y>=0
    return dict(right=int(np.sum(passed&inside&(y==action))),
                wrong=int(np.sum(passed&inside&(y!=action))),
                unknown=int(np.sum(passed&~inside)))


def boundary(y,actions,value,served):
    n=len(y)
    require(y.shape==actions.shape==value.shape==served.shape==(n,) and n>0 and
            np.isfinite(value).all() and served.dtype==bool and (actions>=0).all(),"ranking")
    ref=counts(y,actions,served)
    # A closed >= threshold includes every tie. Also enumerate abstain-all.
    order=np.argsort(-value,kind="stable")
    end=np.r_[0,1+np.flatnonzero(np.diff(value[order])!=0),n]
    known=y>=0
    def prefix(mask):
        return np.r_[0,np.cumsum(mask[order])][end]
    hits=prefix(known&(actions==y))
    wrong=prefix(known&(actions!=y))
    unknown=prefix(~known)
    feasible=np.flatnonzero((wrong<=ref["wrong"])&(unknown<=ref["unknown"]))
    # Earliest maximum gives the least exposure among equally correct prefixes.
    j=feasible[hits[feasible].argmax()]
    best=end[j]
    result=counts(y,actions,value>=value[order[best-1]] if best else np.zeros(n,bool))
    require(result==dict(right=hits[j],wrong=wrong[j],unknown=unknown[j]),"cut")
    return dict(**result,gain=int(hits[j])-ref["right"],cuts=len(end))


def domain(q,r):
    u,p,x=center(q["x"],q["p"],q["z"])
    actions,_=models(u,q["y"],p,x)
    require(r["actions"]=={m:digest(v.tolist()) for m,v in actions.items()},"action pins")
    fields=scores(q)
    active,params=gate(q["x"],q["y"],q["group"],q["z"])
    require(params==r["detector"] and digest(active.tolist())==r["served"]
            and np.array_equal(fields["original"]>=params["threshold"],active),"original")
    results={}
    for part,take in (("all",np.ones(len(x),bool)),("unique",q["keep"])):
        truth=q["test"][take]
        accepted=active[take]
        row={}
        for name,a in actions.items():
            chosen=a[take]
            ref=counts(truth,chosen,accepted)
            target=r["panels"][part]
            arm=target["arms"][name]
            require(ref==dict(right=arm["correct"],wrong=arm["wrong"],unknown=target["false_calls"]),
                    "budget")
            table={z:boundary(truth,chosen,v[take],accepted) for z,v in fields.items()}
            require(table["original"]["gain"]>=0,"original feasible")
            row[name]=dict(reference=ref,upper_bounds=table)
        results[part]=row
    return results


def run(folder,path):
    source=checked(folder/"hint_source.json",SOURCE)
    r=checked(path,SCORES)
    report={}
    for d,meta in source["data"].items():
        with np.load(folder/(d+".npz"),allow_pickle=False) as f:
            q={k:f[k] for k in f.files}
        require(all(pin(q[k])==meta["features"][k]["vectors"] for k in ("x","p","z"))
                and all(digest(q[k].tolist())==meta["labels"][k] for k in ("group","keep","y","test")),
                "inputs")
        report[d]=domain(q,r["cases"][d])
    return dict(source=SOURCE,trial=SCORES,retrospective=True,cases=report)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
