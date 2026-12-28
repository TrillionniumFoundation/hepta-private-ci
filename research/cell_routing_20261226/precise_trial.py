"""Separately measure precision and word transfer, reusing the same candidate rankings."""
from pathlib import Path
from statistics import median
import sys

import numpy as np

from border_fixed import Fixed,step as step22
from border_growth import Extend
from border_precise import Fixed as Normal26,Fast22,Fast26,step as step26
from border_recount import PIN
from circuit_recount import BIDS
from fixed_trial import fit,gate
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_gate import remap
from reserve_trial import arrays,support
from border_fit import features

FIRST="21ff02ec0e73bd34fcb972d3f9570efa137deb81c73f06c2c15eb7c9dc0c945a"
STEPS="4591a5a1e250142303d0bf2bf3d0244aab57f693a5b9b866081a5248cf0196ba"


def single(args,name,tools,inspect):
    method,size=name.split("_")
    if method in ("soft","dense"):
        return fit(args,name,tools,inspect)
    profile=dict(fixed=tools[method],fixed_step=step26 if method.endswith("26") else step22)
    return fit(args,"fixed_"+size,profile,inspect)


def collect(q,baseline,tools,arms):
    rows=[]
    for i,m in enumerate(q["menu"]):
        args=support(q,m)[:3]
        paths={}
        meta={}
        for name in arms:
            record,path,_,_,_=single(args,name,tools,True)
            meta[name]=record
            paths[name]=path
        for bits in (22,26):
            require(meta["normal"+str(bits)+"_full"]==meta["fast"+str(bits)+"_full"],"word equivalence")
        for name,source in [("normal22_full","fixed_full"),("soft_full","soft_full")]:
            require(all(baseline[i][source][k]==v for k,v in meta[name].items()),"previous fit")
        rows.append((args,paths,meta))
    return rows


def trials(rows,tools,arms):
    raw=[]
    for j in range(len(arms)):
        total={}
        order=arms[j:]+arms[:j]
        for name in order:
            ns=dict(make=0,rank=0,update=0,total=0)
            for args,paths,meta in rows:
                report,_,_,_,clock=single(args,name,tools,False)
                require(all(meta[name][k]==v for k,v in report.items()),"timed fit")
                for key,t in clock.items():
                    ns[key]+=t
            total[name]=ns
        print(j,[round(total[z]["total"]/1.e6,1) for z in arms],file=sys.stderr,flush=True)
        raw.append(dict(ns=total,order=order))
    return dict(rounds=raw,summary={z:{k:median(x["ns"][z][k] for x in raw)
                 for k in raw[0]["ns"][z]} for z in arms})


def margins(s,t,y,g):
    winner=s.argmax(1)
    other=t.argmax(1)
    a=np.arange(len(s))
    gap=s[a,winner]-np.partition(s,-2,axis=1)[:,-2]
    envelope=2*np.abs(t-s).max(axis=1)
    change=winner!=other
    require(not (change&(gap>envelope)).any(),"score envelope")
    return dict(agree_strict=int((gap>envelope).sum()),rows=len(s),max_delta=float(envelope.max()/2),
                changed=[[int(j),bool(y[j]>=0),bool(g[j]),float(gap[j]),float(envelope[j])]
                         for j in np.flatnonzero(change)],
                hits=int((y==other).sum()),serviced=int(((y==other)&g).sum()))


def score(q,menu,bid,prior,old,rows,arms,split):
    dev=split=="validation"
    z=q["v" if dev else "z"]
    y=q["val" if dev else "test"]
    masks=gate(q,menu,bid,split)
    results={}
    for name in arms:
        values=[]
        actions=[]
        for i,(args,paths,_) in enumerate(rows):
            base,pool=features(*args,z)
            known=remap(y,q["menu"][i])
            def predict(pair):
                js,w=pair
                return np.column_stack((base,pool[:,js]))@w
            for j,(f,g) in enumerate(zip(paths["soft_full"],paths[name],strict=True)):
                s=predict(f)
                t=predict(g)
                require(digest(s.argmax(1).tolist())==prior[split]["rows"][i]["path"][j],"baseline")
                h=digest(t.argmax(1).tolist())
                actions.append(h)
                if name in ("normal22_full","fast22_full"):
                    require(h==old[split]["service"][i]["fixed_full"]["actions"][j],"old fixed")
                values.append(margins(s,t,known,masks[:,i]))
        final=values[8::9]
        combine=lambda what,items:sum(v[what] for v in items)
        changes=[(j//9,j%9,*c) for j,v in enumerate(values) for c in v["changed"]]
        results[name]=dict(actions=digest(actions),queries=combine("rows",values),
                           certified=combine("agree_strict",values),changes=changes,
                           max_delta=max(v["max_delta"] for v in values),hits=combine("hits",final),
                           serviced=combine("serviced",final))
    return results


def main(folder,source,bids,old,soft,normal22,fast22,normal26,fast26):
    tools=dict(soft=Extend(soft),normal22=Fixed(normal22),fast22=Fast22(fast22),
               normal26=Normal26(normal26),fast26=Fast26(fast26))
    arms=("soft_full","normal22_full","fast22_full","normal26_full",
          "fast26_full","fast26_centers","dense_centers")
    baseline=checked(old/"border_trial.json",PIN)
    first=checked(old/"fixed_trial.json",FIRST)
    previous=checked(old/"fixed_steps.json",STEPS)
    require(digest(previous)==first["steps"],"bench source")
    q=arrays(folder,"freeze")
    rows=collect(q,previous,tools,arms)
    elapsed=trials(rows,tools,arms)
    menu=checked(source/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(bids/"circuit_bid.json",BIDS)
    val=score(q,menu,bid,baseline,first,rows,arms,"validation")
    test=score(arrays(folder,"score"),menu,bid,baseline,first,rows,arms,"test")
    stats={}
    for arm in arms:
        comp=[info[arm] for _,_,info in rows]
        matches=sum(a==b for j,v in enumerate(comp)
                    for a,b in zip(v["select"],baseline["fit"][j]["selected"],strict=True))
        stats[arm]=dict(selected=matches,fit=digest(comp),
                        errors=np.array([v["errors"] for v in comp]).max(axis=(0,1)).tolist(),
                        passed=matches==80 and not (val[arm]["changes"] or test[arm]["changes"]))
    return dict(source=FIRST,images={k:v.image for k,v in tools.items()},
                models=stats,validation=val,test=test,timing=elapsed)


if __name__=="__main__":
    sys.stdout.buffer.write(body(main(*map(Path,sys.argv[1:])))+b"\n")
