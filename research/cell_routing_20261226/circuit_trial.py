"""Retrospective test of single-dispatch routing against the prior CLINC panels."""
from pathlib import Path
import sys

import numpy as np

from circuit_bid import choose,decision,propose,record,schedules
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import RESULT,FROZEN
from reserve_gate import indicators,remap
from reserve_trial import arrays


def validate(data,settings,pred,results=None):
    rows=[]
    for i,(m,(a,old,blend,*_)) in enumerate(zip(data["menu"],pred,strict=True)):
        meta=settings[i] if results is None else results[i]
        require({k:digest(v.tolist()) for k,v in a.items()}==meta["actions"],"changed readout")
        if results is not None:
            ref=meta["results"]
            cut=settings[i]["rule"]["cut"]
            require(digest(old.tolist())==ref["base"]["decisions"] and
                    digest((old if cut is None else blend>=cut).tolist())==
                    ref["calibrated"]["decisions"],"old gate")
        labels=remap(data["val" if results is None else "test"],m)
        rows.append((labels,a,old))
    return rows


def summarize(entries,flags,unknown):
    n=flags.sum(1)
    return dict(passed=[i for i,e in enumerate(entries) if e["passed"]],
                total={k:sum(e["total"][k] for e in entries) for k in entries[0]["total"]},
                served=int((n>0).sum()),multiple=int((n>1).sum()),unknown_served=int(((n>0)&unknown).sum()),
                dispatched=int(n.sum()),decisions=digest(flags.tolist()))


def fit(data,settings):
    pred=propose(data,settings,data["v"])
    rows=validate(data,settings,pred)
    cuts={}
    report={}
    for name,(winner,scores) in schedules(pred).items():
        values=[]
        flags=[]
        entries=[]
        for i,(y,a,old) in enumerate(rows):
            cut=choose(indicators(y,a),old,winner[:,i],scores[:,i])
            mask=decision(winner[:,i],scores[:,i],cut)
            values.append(cut)
            entries.append(record(y,a,old,mask))
            require(max(v for k,v in entries[-1]["delta"].items() if not k.endswith("_hit"))<=0,
                    "calibration error budget")
            flags.append(mask)
        cuts[name]=values
        report[name]=summarize(entries,np.column_stack(flags),data["val"]<0)
    return dict(cuts=cuts,validation=report)


def evaluate(data,settings,results,params):
    pred=propose(data,settings,data["z"])
    rows=validate(data,settings,pred,results)
    summary={}
    detail={}
    for name,(winner,scores) in schedules(pred).items():
        flags=[]
        entries=[]
        for i,(y,a,old) in enumerate(rows):
            mask=decision(winner[:,i],scores[:,i],params["cuts"][name][i])
            entries.append(record(y,a,old,mask))
            flags.append(mask)
        summary[name]=summarize(entries,np.column_stack(flags),data["test"]<0)
        require(summary[name]["multiple"]==0,"overlap")
        detail[name]=entries
    for name in ("base","calibrated"):
        flags=[]
        entries=[]
        for i,(y,a,old) in enumerate(rows):
            cut=settings[i]["rule"]["cut"]
            mask=old if name=="base" or cut is None else pred[i][2]>=cut
            flags.append(mask)
            entries.append(record(y,a,old,mask))
        summary[name]=summarize(entries,np.column_stack(flags),data["test"]<0)
    return dict(summary=summary,details=detail)


def run(folder,src):
    settings=checked(src/"reserve_frozen.json",FROZEN)["menus"]
    prior=checked(src/"reserve_results.json",RESULT)
    config=fit(arrays(folder,"freeze"),settings)
    out=evaluate(arrays(folder,"score"),settings,prior["menus"],config)
    for name in ("base","calibrated"):
        require(out["summary"][name]["total"]==prior["summary"][name]["total"],"old totals")
    return dict(retrospective=True,frozen=FROZEN,reference=RESULT,config=config,**out)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
