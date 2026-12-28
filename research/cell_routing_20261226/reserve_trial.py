"""Validate input hashes, select on development rows, freeze, then score the reserve."""
from pathlib import Path
import sys

import numpy as np

from hint_guard import fit
from hint_trial import gain
from massive_data import checked
from massive_panel import body,digest,require
from reserve_gate import METHODS,calibrate,change,counts,criterion,indicators,predict,remap
from wide_source import pin

SOURCE="95eeec65f7bf7770d2dae7490e11290d540bdd76af7df92f7fa7617e5fbc26f3"


def arrays(folder,stage):
    meta=checked(folder/"source.json",SOURCE)
    shapes=dict(y=(1800,),group=(1800,),val=(3100,),test=(1252,),keep=(1252,),menu=(10,15))
    sizes=dict(x=1800,p=150,v=3100,z=1252)
    require(stage in ("freeze","score"),"stage")
    data={}
    with np.load(folder/"arrays.npz",allow_pickle=False) as f:
        require(set(f.files)==set(shapes)|set(sizes),"fields")
        for key,shape in shapes.items():
            if stage=="freeze" and key in ("test","keep"):
                continue
            a=f[key]
            require(a.dtype==(bool if key=="keep" else np.int64) and a.shape==shape
                    and digest(a.tolist())==meta["labels"][key],key)
            data[key]=a
        for key,n in sizes.items():
            if stage=="freeze" and key=="z":
                continue
            a=f[key]
            require(a.shape==(n,384) and a.dtype==np.float64 and np.isfinite(a).all() and
                    pin(a)==meta["features"][key]["vectors"],key)
            data[key]=a
    require(np.array_equal(np.sort(data["menu"].ravel()),np.arange(150)),"vocabulary")
    return data


def support(q,m):
    y=remap(q["y"],m)
    active=y>=0
    require(np.array_equal(np.bincount(y[active]),np.full(len(m),12)),"counts")
    return q["x"][active],y[active],q["p"][m],q["group"][active]


def freeze(q):
    menus=[]
    for m in q["menu"]:
        x,y,p,groups=support(q,m)
        proxy=fit(x,y,p,groups)
        outcomes=remap(q["val"],m)
        actions,base,score=predict(x,y,p,q["v"],proxy["base"])
        rule=calibrate(outcomes,actions,base,score)
        menus.append(dict(proxy=proxy,rule=rule,menu=digest(m.tolist()),dev=pin(score),
                          actions={k:digest(a.tolist()) for k,a in actions.items()}))
    return dict(source=SOURCE,menus=menus)


def evaluate(q,frozen):
    require(freeze(q)==frozen,"settings changed")
    report=[]
    for m,config in zip(q["menu"],frozen["menus"],strict=True):
        x,y,p,_=support(q,m)
        actions,base,score=predict(x,y,p,q["z"],config["proxy"]["base"])
        labels=remap(q["test"],m)
        rows=indicators(labels,actions)
        require(q["keep"].all(),"unexpected duplicates")
        original=counts(rows,base)
        cut=config["rule"]["cut"]
        gates=dict(base=base,proxy=score>=config["proxy"]["threshold"],
                   calibrated=base if cut is None else score>=cut)
        results={}
        for name,mask in gates.items():
            total=counts(rows,mask)
            delta=change(original,total)
            plus=counts(rows,mask&~base)
            minus=counts(rows,base&~mask)
            require(delta==change(minus,plus),"transition")
            inside=(labels>=0)&mask
            comparison=gain(labels,inside,actions["adaptive"],actions["bp"],len(m))
            results[name]=dict(total=total,change=delta,added=plus,removed=minus,
                               passes=criterion(delta),decisions=digest(mask.tolist()),
                               adaptive_vs_bp=comparison)
        report.append(dict(known=int((labels>=0).sum()),other=int((labels==-2).sum()),
                           unknown=int((labels==-1).sum()),score=pin(score),
                           actions={k:digest(a.tolist()) for k,a in actions.items()},
                           results=results))
    summary={}
    for key in ("base","proxy","calibrated"):
        cases=[r["results"][key] for r in report]
        summary[key]=dict(
            passes=sum(z["passes"] for z in cases),
            total={k:sum(z["total"][k] for z in cases) for k in cases[0]["total"]},
            readout_wins=sum(z["adaptive_vs_bp"]["net"]>0 for z in cases),
            readout_losses=sum(z["adaptive_vs_bp"]["net"]<0 for z in cases))
    return dict(source=SOURCE,frozen=digest(frozen),summary=summary,menus=report,
                passed=summary["calibrated"]["passes"]==10)


if __name__=="__main__":
    data=arrays(Path(sys.argv[1]),sys.argv[2])
    if sys.argv[2]=="freeze":
        result=freeze(data)
    else:
        result=evaluate(data,checked(Path(sys.argv[3]),sys.argv[4]))
    sys.stdout.buffer.write(body(result)+b"\n")
