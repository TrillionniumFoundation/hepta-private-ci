"""Ten services, inherited common decisions, and local per-column growth."""
from pathlib import Path
from statistics import median
import sys

import numpy as np

from border_fit import features,trial
from border_growth import Extend
from circuit_bid import decision,propose,schedules
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_gate import remap
from reserve_trial import arrays,support

BID="c48eb028b22e192674254c2a91c8a99c9eb73660b8015d71b652413f0ba4e160"
MODE="pooled_absolute"


def evaluate(q,split,menus,bid,models):
    validation=split=="validation"
    tests=q["v" if validation else "z"]
    labels=q["val" if validation else "test"]
    pred=propose(q,menus,tests)
    eligible,values=schedules(pred)[MODE]
    rules=bid["config"]["cuts"][MODE]
    ref=bid["config"]["validation"][MODE] if validation else bid["summary"][MODE]
    gates=np.column_stack([decision(eligible[:,i],values[:,i],rule)
                           for i,rule in enumerate(rules)])
    require(digest(gates.tolist())==ref["decisions"] and gates.sum(1).max()<=1,"dispatch")
    summary=[]
    for i,(m,(result,w,states)) in enumerate(zip(q["menu"],models,strict=True)):
        known=remap(labels,m)
        mask=gates[:,i]
        features0,candidate=features(*support(q,m)[:3],tests)
        benchmarks=dict(pred[i][0])
        selected=result["selected"]
        path=[]
        full=np.column_stack((features0,candidate[:,selected]))
        for ids,trained,refit in states:
            design=full[:,:len(trained)]
            require(ids==selected[:len(ids)],"order")
            a=(design@trained).argmax(1)
            b=(design@refit).argmax(1)
            require(np.array_equal(a,b),"intermediate decisions")
            path.append(digest(a.tolist()))
        for name,v in w.items():
            benchmarks[name]=(full[:,:len(v)]@v).argmax(1)
        require(np.array_equal(benchmarks["refit"],benchmarks["native"]),"final decisions")
        def score(a):
            return dict(hits=int((a==known).sum()),selected=int(((a==known)&mask).sum()),
                        errors=int(((a!=known)&mask&(known>=0)).sum()),digest=digest(a.tolist()))
        scores={k:score(a) for k,a in benchmarks.items()}
        best=scores["native"]
        passed=all(best["hits"]>scores[k]["hits"] and best["selected"]>scores[k]["selected"]
                   and best["errors"]<=scores[k]["errors"] for k in ("base","bp128"))
        summary.append(dict(local=int((known>=0).sum()),serviced=int(mask.sum()),
                            other=int((mask&(known==-2)).sum()),unknown=int((mask&(known==-1)).sum()),
                            actions=scores,path=path,passed=passed))
    total={k:{t:sum(s["actions"][k][t] for s in summary) for t in ("hits","selected","errors")}
           for k in summary[0]["actions"]}
    for name in ("adaptive","bp"):
        require(total[name]["selected"]==ref["total"][name+"_hit"] and
                total[name]["errors"]==ref["total"][name+"_miss"],"previous outcomes")
    for key in ("other","unknown"):
        require(sum(s[key] for s in summary)==ref["total"][key],"other")
    return dict(rows=summary,summary=total,dispatch=ref["decisions"],other=ref["total"]["other"],
                unknown=ref["total"]["unknown"],passed=[i for i,r in enumerate(summary) if r["passed"]])


def timing(reports):
    cases=[]
    for j in range(3):
        t=[r["timing"][j]["ns"] for r in reports]
        sums={k:sum(r[k] for r in t) for k in ("bp16","bp128","refit")}
        for k in ("native","rebuild"):
            for field in t[0][k]:
                sums[k+"_"+field]=sum(r[k][field] for r in t)
        cases.append(sums)
    return dict(ns=cases,median_ns={k:median(z[k] for z in cases) for k in cases[0]})


def run(folder,source,bid_source,image):
    q=arrays(folder,"freeze")
    menus=checked(source/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(bid_source/"circuit_bid.json",BID)
    native=Extend(image)
    models=[]
    for i,m in enumerate(q["menu"]):
        item=trial(*support(q,m)[:3],native)
        models.append(item)
        print(i,item[0]["selected"],file=sys.stderr,flush=True)
    reports=[x[0] for x in models]
    val=evaluate(q,"validation",menus,bid,models)
    test=evaluate(arrays(folder,"score"),"test",menus,bid,models)
    setting=digest([[x["selected"],x["state"],x["design"]] for x in reports])
    return dict(image=native.image,retrospective=True,gate=BID,fit=reports,selection=setting,
                timing=timing(reports),validation=val,test=test,passed=len(test["passed"])==10)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
