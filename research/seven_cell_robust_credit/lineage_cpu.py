"""CPU certificate using equivalence classes instead of scanning site triples on GPU."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from lineage_rule import BASE,GRID,PAIRS,PARENT,S
from lineage_source import check,digest,wire


def classify(rows):
    classes={}
    for i,item in enumerate(rows):
        entry=classes.setdefault(tuple(item),[i,0])
        entry[1]+=1
    return [(key,*value) for key,value in classes.items()]


def reduce_sites(rows):
    count=held=success=both=0
    best=unconditional=-10**18
    first=None
    for tr in product(*map(classify,rows)):
        (a,i,n),(b,j,m),(c,k,u)=tr
        pairs=[a[l]+b[l] for l in range(4)]
        pairs+=[a[l]+c[l] for l in range(4)]
        pairs+=[b[l]+c[l] for l in range(4)]
        low=min(pairs)
        mult=n*m*u
        count+=mult
        success+=mult*(low>0)
        unconditional=max(unconditional,low)
        if a[4]+b[4]+c[4]>=0:
            held+=mult
            both+=mult*(low>0)
            if best<low or (best==low and [i,j,k]<first):
                best=low
                first=[i,j,k]
    check(first is not None and count==462**3)
    return dict(pairs=count,held=held,no_replay_pass=success,passed=both,best=best,
                no_replay_best=unconditional,first=first)


def cpu(data,old,score):
    first=GRID.index(BASE)
    parent=GRID.index(PARENT)
    rotated=[GRID.index(z[1:]+z[:1]) for z in GRID]
    weight=np.array(GRID,dtype=np.int64)
    spread=np.array([[w[i]*w[j] for i,j in PAIRS] for w in GRID],dtype=np.int64)
    penalty=np.array([[S*S*sum((a-b)**2 for a,b in zip(w,v,strict=True)) for w in GRID]
                      for v in GRID],dtype=np.int64)
    def loss(stats):
        return 6*(weight@stats[:6])-spread@stats[6:]
    cases={}
    for policy in ("paid","full"):
        notes=[]
        values=[]
        for name in data["sites"]:
            carry=[0]*21
            centers=[first,first]
            details=[]
            history=[]
            for i,item in enumerate(data["table"][name]):
                train,valid,future=map(loss,(item["train"],item["valid"],item["future"]))
                allowed=set(range(6)) if policy=="full" else set(item["account"]["accepted"])
                active=[j for j,w in enumerate(GRID) if all(w[i]==0 for i in set(range(6))-allowed)]
                def publish(j):
                    return j if valid[j]<valid[parent] else parent
                adopted=[publish(active[int(i)]) for i in
                         (penalty[:,active]+train[active]).argmin(axis=1)]
                bare=publish(min(active,key=lambda j:train[j]))
                previous,current=centers[-2:]
                carry=[x+y for x,y in zip(carry,item["train"],strict=True)]
                centers.append(int((penalty[first]+loss(carry)).argmin()))
                residual=[int(future[j]) for j in adopted]
                if not i:
                    initial=residual
                margins=[[residual[previous]-v,residual[first]-v,int(future[bare])-v,
                          residual[rotated[j]]-v,initial[previous]-initial[j]]
                         for j,v in enumerate(residual)]
                if policy=="paid":
                    ref=old["track"][name][i]["selection"]
                    check(list(GRID[current])==ref["center"] and list(GRID[previous])==ref["previous"])
                    check(list(GRID[centers[-1]])==ref["successor"])
                    check(list(GRID[adopted[current]])==ref["used"]["new"])
                    scores=score["site"][name][str(i+1)]["loss"]
                    check(residual[current]==scores["new"])
                    check(margins[current][:4]==[scores[k]-scores["new"] for k in
                                                ("previous","reset","pure","shuffle")])
                history.append(margins)
                details.append(dict(previous=previous,current=current,next=centers[-1],
                                    alternatives=len(set(adopted)),chosen=adopted[current],
                                    score=residual[current],gain=margins[current],
                                    digest=digest(margins)))
            notes.append(details)
            values.append(history)
        bounds=[reduce_sites([task[j] for task in values]) for j in (1,2,3)]
        cases[policy]=dict(controls=notes,bounds=bounds)
    return dict(cases=cases,grid=digest(GRID),inputs=digest(data))


if __name__=="__main__":
    files=[Path(k).read_bytes() for k in sys.argv[1:]]
    check(sha256(files[1]).hexdigest()=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    check(sha256(files[2]).hexdigest()=="7f30161341df3da02d95f0a4d8a2fd29a959c6af218ad03764b7263db669bd85")
    value=cpu(*[json.loads(raw) for raw in files[:3]])
    if len(files)>3:
        check(json.loads(files[3])["result"]==value)
    sys.stdout.buffer.write(wire(value))
