"""Recompute all five streams with per-class selection and alternative formulas."""
from fractions import Fraction
from hashlib import sha256
from math import comb
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import digest,require
from pooled_replay import act,center,outcome
from resample_trial import source
from wide_replay import recover


def selection(tag,trial,q):
    ids=list(map(int,q["ids"]))
    weights=[sha256(("cell-support-528c/v1/%s/%d/%d"%(tag,trial,i)).encode()).hexdigest()
             for i in ids]
    require(len(set(weights))==len(ids),"unique order")
    columns=[sorted(map(int,np.flatnonzero(q["train"]==i)),key=weights.__getitem__)[:10]
             for i in range(len(q["p"]))]
    for n in (2,5,10):
        selected=sorted([v for col in columns for v in col[:n]],key=weights.__getitem__)
        require(len(set(selected))==n*len(q["p"]),"balanced")
        yield str(n),selected,digest([ids[i] for i in selected])


def aggregate(records):
    net=[]
    positive=0
    strict=0
    wins=0
    for h in records:
        p,g,f,q,t=h["hits"]
        net.append(p-g)
        wins+=int(p>g and p>=f and p>=q and p>=t)
        positive+=int(p>g)
        strict+=int(h["original_gate"])
    n=len(net)
    require(n==64,"draw count")
    tail=1-sum(Fraction(comb(n,i),4**n)*3**i for i in range(wins))
    return dict(successes=wins,strict=strict,total_gain=sum(net),tail=str(tail),
                range=[min(net),max(net)],win_tie_loss=[positive,net.count(0),n-positive-net.count(0)],
                passes=(wins>=57 and sum(net)>0))


def replay(folder,tag,cert,doc):
    q=source(folder,tag,checked(folder/"resample_source.json",cert)["tasks"][tag])
    names=["pooled","bp","fixed","quadratic","prior"]
    require(doc["source"]==cert and doc["tag"]==tag and doc["arms"]==names and
            set(doc["rows"])==set(doc["summary"])=={"2","5","10"},"schema")
    flags=np.full(len(q["test"]),True)
    for i in range(64):
        for key,sel,stamp in selection(tag,i,q):
            r=doc["rows"][key][i]
            require(stamp==r["support"],"draw order")
            u,p,x=center(q["x"][sel],q["p"],q["z"])
            y=q["train"][sel]
            v=recover(u,y,p,x,dict(bp=[0,16,16],edit=[.5,.5,0.]))
            v["quadratic"]=v.pop("edit")
            v["pooled"]=act(u,y,p,x)
            require(digest({k:v[k].tolist() for k in names})==r["actions"],"action replay")
            data=outcome(q["test"],flags,v)
            require([data["hits"][k] for k in names]==r["hits"] and
                    data["passed"]==r["original_gate"],"paired gains")
        if i%8==7:
            print(tag,i+1,"verified",flush=True)
    require({k:aggregate(v) for k,v in doc["rows"].items()}==doc["summary"],"rollup")


if __name__=="__main__":
    root,tag,cert,receipt,pin=sys.argv[1:]
    replay(Path(root),tag,cert,checked(Path(receipt),pin))
