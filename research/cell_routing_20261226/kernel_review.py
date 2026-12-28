"""Post-score decomposition. No parameter search or new deployment choice."""
from collections import Counter
from itertools import product
import json
import sys

import numpy as np

from kernel_fifth import ROOT,fifth
from kernel_primal import SETTINGS,aggregate,apply,partition
from kernel_trial import ARMS,GROUPS,build,score,setup
from massive_panel import body,digest,require

PIN="6cafe25b674ce6ed74c2c7e2638c5b92f432defa375ac0a8c7e34944c8505828"


def choose(values):
    require(values.shape==(3600,60) and np.isfinite(values).all(),"scores")
    # The original domain is induced by the unmasked winner, so the second
    # argmax in its domain has the same winner.
    return (values-np.arange(60)*1.e-10).argmax(axis=1)


def supported(raw,new,counts):
    return np.where((counts[raw]>0)&(counts[new]>0),new,raw)


def analyze(y,prior,k,b,n,mask):
    only_k=mask&(k==y)&(b!=y)
    only_b=mask&(b==y)&(k!=y)
    both=mask&(k==y)&(b==y)
    diff=(only_k.astype(int)-only_b).sum(axis=1)
    require(not np.any((only_k|only_b)&(n[y]==0)),"protected truth")
    wins=Counter(diff.tolist())
    def decomposition(m):
        return [int((m&cond).sum()) for cond in
                (prior==y,(prior!=y)&(k==prior),(prior!=y)&(b==prior),
                 (prior!=y)&(k!=prior)&(b!=prior))]
    rows={}
    for name,sel in (("absent",n[y]==0),("one",n[y]==1),("two",n[y]==2),("many",n[y]>=3)):
        rows[name]=[int((sel&cond).sum()) for cond in (mask,only_k,only_b,both)]
    return dict(count=int(mask.sum()),both=int(both.sum()),only_kernel=decomposition(only_k),
                only_bp=decomposition(only_b),disagreements=int((mask&(k!=b)).sum()),
                source_hist={str(i):wins[i] for i in sorted(wins)},by_support=rows)


def run():
    task,data,demo,choice,heads,_,_,_=setup()
    require(tuple(choice["full"]["params"])==SETTINGS,"decision")
    panel=fifth(task,ROOT,PIN)
    report=json.loads((ROOT/"kernel_g.json").read_bytes())
    require(report["meta"]==PIN,"panel")
    x,p=panel.examples,data.p
    raw=choose(x@p)
    buckets=partition(demo,data.x,p)
    before=aggregate(buckets,15,7)
    actions={key:supported(raw,choose(score(heads[key],x)),before.counts) for key in ARMS}
    require(digest({k:v.tolist() for k,v in actions.items()})==report["result"]["pred"],
            "full prediction replay")
    k=actions["kernel"].reshape(-1,10)
    b=actions["bp"].reshape(-1,10)
    y=panel.y.reshape(-1,10)
    prior=raw.reshape(-1,10)
    result={}
    for key,active in (("all",np.ones_like(y,dtype=bool)),("clean",(~panel.earlier).reshape(-1,10))):
        result[key]={}
        for group,part in GROUPS.items():
            mask=np.zeros_like(active)
            mask[:,part]=active[:,part]
            out=analyze(y,prior,k,b,before.counts,mask)
            base=report["result"][key]["groups"][group]
            require(out["count"]==base["count"] and
                    out["both"]+sum(out["only_bp"])==base["correct"]["bp"] and
                    out["both"]+sum(out["only_kernel"])==base["correct"]["kernel"],
                    "hit totals")
            hist=out["source_hist"]
            ref=base["effect"]["bp"]
            require([sum(v for i,v in hist.items() if int(i)*s>0) for s in (1,-1)]==
                    [ref["w"],ref["l"]] and hist["0"]==ref["ties"] and
                    sum(int(i)*v for i,v in hist.items())==ref["gain"],"source totals")
            result[key][group]=out
    records=[]
    for peers,sources in product(range(16),range(8)):
        left=aggregate(buckets,peers,sources)
        if peers and sources:
            indices,targets=demo.admit(peers,sources)
        else:
            indices=targets=np.empty(0,dtype=int)
        direct=build("kernel",data.x[indices],targets,p,choice)
        oracle=direct.scores(x)
        counts=np.bincount(targets.astype(int),minlength=60)
        require(np.array_equal(counts,left.counts),"admitted support")
        prediction=supported(raw,choose(oracle),counts)
        actual=apply(x,p,left.solve())
        require(np.max(abs(actual-oracle))<1.e-11 and
                np.array_equal(supported(raw,choose(actual),left.counts),prediction),
                "distributed primal")
        if peers==15 and sources==7:
            require(np.array_equal(prediction,actions["kernel"]),"selected full head")
        records.append([peers,sources,len(indices),digest(prediction.tolist())])
    return dict(breakdown=result,states=len(records),predictions=len(records)*len(x),
                readbacks=digest(records),mask_full=records[-1][3])


if __name__=="__main__":
    sys.stdout.buffer.write(body(run())+b"\n")
