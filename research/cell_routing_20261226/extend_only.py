"""Keep original answers. Allocate additional questions to otherwise unused services."""
import sys
from pathlib import Path
import numpy as np
from circuit_recount import BIDS
from expand_features import properties,project,value,outcome
from expand_trial import fit,reference,votes,assess,choose
from extend_source import read
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_trial import arrays

FIRST="0814dec3208e40801c7c9a725e0fa04dd759b2f23985dac8db541fbc06bae201"
OLD="bdee6b1cf6a8508b4a86b6e0f15a21e673395529074b5172da09e06729b160c4"
GATES=("none","prior","separate","common")
POLICIES=("adaptive","bp","vote")
NAMES=tuple(a+"_"+p for a in GATES for p in POLICIES)


def calibration(dev,truth,params,rules):
    first=[]
    budgets=np.zeros(4,dtype=np.int64)
    for r,y,k,policy in zip(dev,truth,params,rules,strict=True):
        free=~r["old"]
        z=value(r,k)[free]
        errors=outcome(r["merged"],y)[free]
        first.append((errors,z))
    all_scores=np.concatenate([z for e,z in first])
    if not len(all_scores):
        raise ValueError("no unused offers")
    common=choose(np.vstack([e for e,z in first]),budgets,all_scores,np.zeros_like(all_scores,dtype=bool))
    shared=common["cut"]
    limits=[]
    for i,(out,z) in enumerate(first):
        selected=choose(out,budgets,z,np.zeros_like(z,dtype=bool))
        require(selected["feasible"],"admission")
        limits.append(dict(prior=rules[i]["extend_ridge"]["cut"],none=None,
                           separate=selected["cut"],common=shared))
    return limits


def metrics(row,y,model,policy,limits):
    old=row["old"]
    pred=row["merged"]
    z=value(row,model)
    ref=reference(row,y)
    frozen=votes(row,policy,model)["extend_ridge"][0]
    result={}
    detail={}
    for method in GATES:
        cut=limits[method]
        take=(~old)&(z>=cut) if cut is not None else np.zeros_like(old)
        if method=="prior":
            require(np.array_equal(old|take,frozen),"first admission")
        counts=outcome(pred,y)[take].sum(0)
        detail[method]=dict(new=counts.tolist(),
                            rows=digest(np.column_stack((row["ids"][take],pred[take])).tolist()))
        for base in POLICIES:
            answer=np.where(old,row[base],pred)
            mask=old|take
            require(np.array_equal(answer[old],row[base][old]),"overwritten answer")
            total=outcome(answer,y)[mask].sum(0)
            prior=outcome(row[base],y)[old].sum(0)
            require(np.array_equal(total,prior+counts),"budget conservation")
            delta=total-ref
            result[method+"_"+base]=dict(total=total.tolist(),gain=int(delta[0]),
                strict=bool(delta[0]>0 and max(delta[1:])<=0),
                actions=digest(np.column_stack((row["ids"][mask],answer[mask])).tolist()))
    return dict(reference=ref.tolist(),offered=int((~old).sum()),additional=detail,results=result)


def study(data,labels,models,rules,limits,n):
    rows=[metrics(*a) for a in zip(data,labels,models,rules,limits,strict=True)]
    ids=np.concatenate([q["ids"] for q in data])
    require(len(np.unique(ids))==len(ids) and np.all((ids>=0)&(ids<n)),"multiple services")
    base={}
    for arm in NAMES:
        items=[r["results"][arm] for r in rows]
        total=np.array([r["total"] for r in items])
        thresholds=np.array([r["reference"] for r in rows])
        base[arm]=dict(correct=int(total[:,0].sum()),miss=int(total[:,1].sum()),
                       wrong=int(total[:,2].sum()),unknown=int(total[:,3].sum()),
                       beyond=np.sum(total[:,1:]>thresholds[:,1:],axis=0).tolist(),
                       strict=sum(r["strict"] for r in items),
                       hit_wins=sum(r["gain"]>0 for r in items))
    extra={k:np.sum([r["additional"][k]["new"] for r in rows],axis=0).tolist() for k in GATES}
    return dict(panel=n,winners=len(ids),services=rows,summary=base,additional=extra)


def run(folder,settings,bids,stage,*extra):
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(Path(bids)/"circuit_bid.json",BIDS)
    q=arrays(Path(folder),"freeze")
    data,labels=properties(q,menus,bid,True)
    rules,params=fit(data,labels)
    parent=checked(Path("expand_frozen.json"),FIRST)
    require(rules==parent["rules"] and assess(data,labels,rules,params,len(q["val"]))==parent["dev"],
            "development reproduction")
    limits=calibration(data,labels,params,rules)
    dev=study(data,labels,params,rules,limits,len(q["val"]))
    require(dev["additional"]["prior"]==parent["dev"]["summary"]["extend_ridge"]["added"],
            "prior debit")
    require(all(not any(dev["additional"][k][1:]) for k in ("none","separate","common")),
            "development debit")
    result=dict(parent=FIRST,limits=limits,study=dev)
    if stage=="freeze" and not extra:
        return result
    require(result==checked(Path("extend_frozen.json"),extra[0]),"frozen model")
    if stage=="reserve":
        q=arrays(Path(folder),"score")
        data,labels=properties(q,menus,bid,False)
        history=checked(Path("expand_test.json"),OLD)["test"]
        require(assess(data,labels,rules,params,len(q["test"]))==history,"first replay")
        score=study(data,labels,params,rules,limits,len(q["test"]))
        require(score["additional"]["prior"]==history["summary"]["extend_ridge"]["added"],"addition")
        return dict(frozen=extra[0],prior=OLD,study=score)
    require(stage=="official" and len(extra)==3,"stage")
    stamp=checked(Path("extend_mask.json"),extra[1])
    source=checked(Path("extend_source.json"),stamp["source"])
    z,y=read(Path(extra[2]),source)
    data,labels=project(q,menus,bid,z,y,stamp["decisions"])
    require(stamp["counts"]==[int(r["old"].sum()) for r in data],"official gate")
    return dict(frozen=extra[0],stamp=extra[1],study=study(data,labels,params,rules,limits,len(y)))


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
