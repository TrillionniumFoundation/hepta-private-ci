"""Independent reserve recount and hindsight limit of each frozen ordering."""
from pathlib import Path
import sys

import numpy as np

from hint_frontier import scores
from hint_replay import gate,models
from massive_data import checked
from massive_panel import body,digest,require
from pooled_replay import center
from reserve_trial import arrays

RESULT="3ecbd029fa635680788ee6f353db1255d01b81c2594e90721060c5807ffcf61b"
FROZEN="1684a6cb067dd928b06be4b1dc4580b850f548981668defb83e83122097872a6"


def events(y,a,b):
    return np.array([a==y,(a!=y)&(y>=0),b==y,(b!=y)&(y>=0),y==-2,y==-1])


def tab(v):
    return dict(zip(("adaptive_hit","adaptive_miss","bp_hit","bp_miss","other","unknown"),
                    list(map(int,v)),strict=True))


def feasible(d):
    return d[0]>0 and d[2]>0 and max(d[1],d[3],d[4],d[5])<=0


def best(values,rows,original):
    # Accept at each unique score directly. Use no prefix sums from training.
    before=rows[:,original].sum(1)
    opt=None
    for v in np.unique(values):
        delta=rows[:,values>=v].sum(1)-before
        if feasible(delta):
            a,x,b,y,r,t=map(int,delta)
            opt=max(opt or (0,), (min(a,b),a+b,-t,-r,-x-y,float(v)))
    return opt


def read(q,m,z,labels):
    lookup={c:j for j,c in enumerate(m)}
    ix=np.array([i for i,v in enumerate(q["y"]) if v in lookup])
    known=q["x"][ix]
    names=q["p"][m]
    assigned=np.array([lookup[c] for c in q["y"][ix]])
    y=np.array([lookup.get(v,-1 if v==-1 else -2) for v in labels])
    group=q["group"][ix]
    orig,_=gate(known,assigned,group,z)
    u,p,x=center(known,names,z)
    a,_=models(u,assigned,p,x)
    blend=scores(dict(x=known,p=names,z=z,y=assigned))
    return events(y,a["adaptive"],a["bp"]),orig,blend,{k:digest(a[k].tolist()) for k in ("adaptive","bp")}


def run(folder,src):
    q=arrays(folder,"score")
    ref=checked(src/"reserve_results.json",RESULT)
    frozen=checked(src/"reserve_frozen.json",FROZEN)
    require(digest(frozen)==ref["frozen"],"precommit")
    report=[]
    for m,config,observed in zip(q["menu"],frozen["menus"],ref["menus"],strict=True):
        d,g,f,actions=read(q,m,q["v"],q["val"])
        require(actions==config["actions"],"development actions")
        optimum=best(f["blend"],d,g)
        cut=config["rule"]["cut"]
        require((optimum is None)==(cut is None) and
                (cut is None or abs(optimum[-1]-cut)<1.e-12),"development threshold")
        rows,base,sc,test=read(q,m,q["z"],q["test"])
        require(test==observed["actions"],"evaluation actions")
        served=base if cut is None else sc["blend"]>=cut
        earlier=rows[:,base].sum(1)
        for label,mask in (("proxy",sc["blend"]>=config["proxy"]["threshold"]),
                           ("base",base),("calibrated",served)):
            entry=observed["results"][label]
            now=rows[:,mask].sum(1)
            require(digest(mask.tolist())==entry["decisions"] and tab(now)==entry["total"]
                    and tab(now-earlier)==entry["change"] and bool(feasible(now-earlier))==entry["passes"]
                    and tab(rows[:,mask&~base].sum(1))==entry["added"]
                    and tab(rows[:,base&~mask].sum(1))==entry["removed"],"recount")
        attainable={}
        for key,value in sc.items():
            opt=best(value,rows,base)
            attainable[key]=opt[0] if opt else 0
        report.append(dict(realized=observed["results"]["calibrated"]["passes"],
                           upper=attainable))
    return dict(retrospective=True,results=RESULT,config=FROZEN,menus=report)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
