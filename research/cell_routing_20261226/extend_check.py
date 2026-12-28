"""Independent scalar recount from the frozen per-service features and old decision masks."""
from pathlib import Path
import sys
import numpy as np

from circuit_recount import BIDS
from expand_features import project,properties,ridge
from extend_source import read
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_trial import arrays

ROOT=Path(__file__).resolve().parent
PINS={
    "expand_frozen":"0814dec3208e40801c7c9a725e0fa04dd759b2f23985dac8db541fbc06bae201",
    "expand_test":"bdee6b1cf6a8508b4a86b6e0f15a21e673395529074b5172da09e06729b160c4",
    "extend_frozen":"6edcb0da782f2370e1b3f45bba645f03a79ff1507bae9bba7410c6c04a2bdf9b",
    "extend_mask":"96f4efa8fc9b543cd1be82ff44c60eaba7bcdd2ad4a414041f57cc93a055215a",
    "extend_official":"ffbded181489ed662e6134c3824527bc46e0c2b83615c421b7d933091e81de3d",
    "extend_reserve":"5e9aba7db35e98034c7157132ed82e1961e23ef8aaa3f81f5fd205add3132efd"}
RULES=("none","prior","separate","common")
BASES=("adaptive","bp","vote")


def result(x,y):
    if y==-1:
        return 3
    if y==-2:
        return 2
    require(y>=0,"class")
    return int(x!=y)


def safe_prefix(pairs):
    # Largest score of an erroneous dispatch excludes the entire tie group.
    lo=max((v for v,k in pairs if k),default=float("-inf"))
    return min((v for v,k in pairs if v>lo),default=None)


def utility(x,fit):
    y=(x-np.asarray(fit["mu"]))/np.asarray(fit["std"])
    return (y@fit["w"]+np.array(fit["mean"]))@np.array([1.,-2.,-4.,-6.])


def recount(rows,labels,params,cuts,report):
    n=report["panel"]
    seen=set()
    proof=[]
    extra={}
    for i,(row,y,fit,bounds,saved) in enumerate(zip(rows,labels,params,cuts,report["services"],strict=True)):
        z=utility(row["features"],fit)
        actions={}
        events={}
        for j,idx in enumerate(row["ids"].tolist()):
            require(idx not in seen and 0<=idx<n,"service winner")
            seen.add(idx)
        for name in RULES:
            threshold=bounds[name]
            more=[]
            event=[0]*4
            for j,idx in enumerate(row["ids"].tolist()):
                if row["old"][j] or threshold is None or z[j]<threshold:
                    continue
                act=int(row["merged"][j])
                event[result(act,int(y[j]))]+=1
                more.append([idx,act])
            require(saved["additional"][name]==dict(new=event,rows=digest(more)),"new actions")
            events[name]=event
            for base in BASES:
                name2=name+"_"+base
                pred=[[int(idx),int(row[base][j])] for j,idx in enumerate(row["ids"]) if row["old"][j]]
                original=dict(pred)
                pred=sorted(pred+more)
                answers=dict(pred)
                require(len(answers)==len(pred) and original.items()<=answers.items(),"original actions")
                out=[0]*4
                for idx,truth in zip(row["ids"].tolist(),y.tolist(),strict=True):
                    if idx in answers:
                        out[result(answers[idx],truth)]+=1
                require(saved["results"][name2]["actions"]==digest(pred) and
                        saved["results"][name2]["total"]==out,"decisions")
                actions[name2]=out
        a,b=actions["none_adaptive"],actions["none_bp"]
        r=[max(a[0],b[0]),min(a[1],b[1]),a[2],a[3]]
        require(r==saved["reference"] and a[2:]==b[2:],"baseline")
        proof.append((r,actions))
        extra[i]=events
    require(len(seen)==report["winners"],"winner count")
    for arm,summary in report["summary"].items():
        totals=[sum(a[arm][i] for r,a in proof) for i in range(4)]
        strict=sum(a[arm][0]>r[0] and all(a[arm][i]<=r[i] for i in (1,2,3)) for r,a in proof)
        violations=[sum(a[arm][i]>r[i] for r,a in proof) for i in (1,2,3)]
        require([summary[k] for k in ("correct","miss","wrong","unknown")]==totals and
                summary["strict"]==strict and summary["beyond"]==violations,"aggregate")
    for gate in RULES:
        total=[sum(item[gate][i] for item in extra.values()) for i in range(4)]
        require(report["additional"][gate]==total,"additional")
    return dict(count=n,actions_checked=len(seen)*len(BASES)*len(RULES),
                required=sum(r[0]+1 for r,a in proof),changed_originals=0,
                additional=report["additional"])


def run(folder,settings,bids,larger):
    data={k:checked(ROOT/(k+".json"),v) for k,v in PINS.items()}
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(Path(bids)/"circuit_bid.json",BIDS)
    q=arrays(Path(folder),"freeze")
    dev,truth=properties(q,menus,bid,True)
    rules=data["expand_frozen"]["rules"]
    cuts=data["extend_frozen"]["limits"]
    params=[ridge(dev,truth,j) for j in range(10)]
    scores=[]
    for row,y,fit,limits,old in zip(dev,truth,params,cuts,rules,strict=True):
        z=utility(row["features"],fit)
        pairs=[(float(z[i]),result(row["merged"][i],y[i])) for i in range(len(z)) if not row["old"][i]]
        scores.extend(pairs)
        require(digest(fit)==old["fit"] and safe_prefix(pairs)==limits["separate"] and
                limits["prior"]==old["extend_ridge"]["cut"] and limits["none"] is None,"threshold")
    require(all(c["common"]==safe_prefix(scores) for c in cuts),"pooled threshold")
    output=dict(dev=recount(dev,truth,params,cuts,data["extend_frozen"]["study"]))
    a=properties(arrays(Path(folder),"score"),menus,bid,False)
    output["reserve"]=recount(*a,params,cuts,data["extend_reserve"]["study"])
    require(output["reserve"]["additional"]["prior"]==
            data["expand_test"]["test"]["summary"]["extend_ridge"]["added"],"retained")
    fixed=data["extend_mask"]
    z,y=read(Path(larger),checked(ROOT/"extend_source.json",fixed["source"]))
    official=project(q,menus,bid,z,y,fixed["decisions"])
    output["official"]=recount(*official,params,cuts,data["extend_official"]["study"])
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
