"""Recover representable exact edits with a matching minimum integer norm."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import bridge as br
from grow_trial import dump
from hard_train import generate,values
from hard_score import score,BIND,GRID
from integer_edit import repair
from probe_build import studies
from teachers import HERE,require

PLAN="cf5e2a455c18804702dcfdc6c7a6ac44aa8d75343e32de1633d9812a770e6780"
PRIOR="dc7c1b97139d8a8cbbfae1b8e87db902085a042bdfd42c1bd14d54e6c57258f6"


def solve(train,prepared,exact,lock,details):
    claims={}
    active={}
    totals=Counter()
    previous=Counter()
    stamp=sha256()
    for i,d in enumerate(details):
        tag=lock["order"][i//16]
        args,controls=prepared[tag]
        a,n=GRID[i%16]
        k=f"{a}_{n}"
        before=values(exact[tag][k])
        after=before
        if "norm2" in d and d["norm2"]<=1:
            w=values(controls[n]["frozen"])
            old,key,_=br.roles(*args)
            anchors=[values(train[s].x[t]) for t in range(16) for s in old][:a]
            rows=train[key]
            sample=[(values(x),int(y)) for x,y in zip(rows.x[:n],rows.y[:n],strict=True)]
            after,proof=repair(w,anchors,sample,before,d)
            changed=after!=before
            claims[str(i)]=dict(tag=tag,grid=k,prior=d["reason"],**proof,
                                different=changed,delta=[x-y for x,y in zip(after,w,strict=True)])
            previous[d["reason"]]+=1
            totals[proof["result"]]+=1
            if changed:
                require(d["reason"]=="round_values","prior")
        active.setdefault(tag,{})[k]=np.array(after,np.int64)
        stamp.update(active[tag][k].astype("<i8").tobytes())
    require(len(claims)==72 and previous==Counter(round_values=39,changed=33),"support")
    return active,dict(claims=claims,total=totals,previous=previous,active=stamp.hexdigest(),
                       different=sum(p["different"] for p in claims.values()),
                       verified=sum(p["complete"] for p in claims.values()))


def run(tau,tele,output):
    require(sha256((HERE/"INTEGER_PLAN.md").read_bytes()).hexdigest()==PLAN and
            sha256((HERE/"hard_score.json").read_bytes()).hexdigest()==PRIOR,"sources")
    material=studies(tau,tele)
    train=br.panels(material,0)
    prepared,exact,_,lock,records=generate(train)
    require(sha256(dump(lock)).hexdigest()==BIND,"frozen")
    fixed,certificates=solve(train,prepared,exact,lock,records)
    comparison=score(br.panels(material,2),prepared,exact,fixed)
    older=json.loads((HERE/"hard_score.json").read_bytes())["comparison"]
    diff={}
    for k,result in comparison.items():
        means=result["means"]
        wins=result["wins"]
        for name in ("frozen","local","raw","soft","exact"):
            require(dump(means[name])==dump(older[k]["means"][name]),"comparison arm")
        trial=means["native"]
        delta={s:trial[s]-means["exact"][s] for s in trial}
        diff[k]=dict(mean=trial,change=delta,wins=wins["native"],
                     edits=sum(x["grid"]==k and x["different"] for x in certificates["claims"].values()))
        if k=="16_128":
            diff[k]["paired"]={t:[fold["exact"],fold["native"]] for t,fold in
                               (result.get("folds") or {}).items()}
    report=dict(lock=BIND,plan=PLAN,reference=PRIOR,results=diff,
                passed=diff["16_128"]["wins"]["joint"]==20,**certificates)
    with output.open("xb") as f:
        f.write(dump(report))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
