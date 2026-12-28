"""Independent reconstruction from raw hourly records and enumeration of the full update grid."""
from collections import Counter
import csv
from datetime import datetime,timedelta
from fractions import Fraction
from hashlib import sha256
from itertools import combinations_with_replacement,product
import json
from pathlib import Path
import re
import sys

import numpy as np

S=1024
D=6144
NAMES=("cache","relative","absolute","level","gap","mix")
SITES=("65db-xm6k","avwm-i8ym","upms-nr8w")
PRIMARY=(*NAMES,"E","R","hard","Jeffreys")
SECONDARY=("previous","reset","pure","shuffle")
U=[1]*6
GRID=sorted([t.count(j) for j in range(6)] for t in combinations_with_replacement(range(6),6))
SPACE=np.array(GRID,dtype=np.int64)
SUPPORT=list(product(range(24),range(2),range(2),range(2)))


def check(ok):
    if not ok:
        raise ValueError("independent lineage check")


def wire(item):
    return (json.dumps(item,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")


def value(raw):
    return sha256(raw).hexdigest()


def load(ab,c,site,g,record):
    # One relative hour index per generation. Never borrow from a previous generation.
    start=datetime(2026,1,5)+timedelta(weeks=11*(g-1))
    hours={}
    for folder,part,left,right in ((ab,"AB",0,1344),(c,"C",1344,1848)):
        label=f"{site}-{g}-{part}.csv"
        path=folder/label
        info=record[label]
        check(value(path.read_bytes())==info["sha256"])
        unique={}
        with path.open("r",encoding="ascii",newline="") as f:
            rows=csv.reader(f)
            check(next(rows)==["date",dict(zip(SITES,("fremont_bridge","_2nd_ave_cycletrack",
                                                       "spokane_st_bridge_total")))[site]])
            for text,n in rows:
                t=datetime.fromisoformat(text)
                i=(t-start)//timedelta(hours=1)
                check(left<=i<right)
                legal=t==start+timedelta(hours=i) and re.fullmatch("[0-9]+(\\.0+)?",n)
                if i in unique or not legal or Fraction(n)>1000000:
                    unique[i]=None
                else:
                    unique[i]=int(Fraction(n))
        hours.update({i:n for i,n in unique.items() if n is not None})
        check(sum(left<=i<right for i in hours)==info["hours"])
    signs={i:int(abs(n-hours[i-168])>20) for i,n in hours.items() if i-168 in hours}
    items=[]
    for i in sorted(signs):
        if i-168 in signs and i-336 in signs:
            items.append((i//24,(i%24,int((i//24)%7>4),signs[i-336],signs[i-168]),signs[i]))
    return items


def predictions(samples):
    def features(k):
        h,w,x,z=k
        return h,0,2*x+z,2*h+w,4*h+2*x+z,16*w+h//6*4+2*x+z
    freq=Counter()
    yes=Counter()
    for day,k,y in samples:
        if day<35:
            for t in enumerate(features(k)):
                freq[t]+=1
                yes[t]+=y
    allp={}
    for k in SUPPORT:
        ps=[]
        for j,b in enumerate(features(k)):
            n,a=freq[j,b],yes[j,b]
            if j<4:
                p=Fraction(a+Fraction(1,2),n+1)
            else:
                p=(a+4*Fraction(ps[(j-4)*2],S))/(n+4)
            ps.append(int(p*S))
        allp[k]=ps
    return allp


def batch(data,p,first,end):
    rows=[(p[k],y) for day,k,y in data if first<=day<end]
    a=np.array([t for t,_ in rows],dtype=np.int64)
    b=np.array([y for _,y in rows],dtype=np.int64)
    return (a.T-S*b)


def infer(data,p,z):
    external=z["gepa"]
    masks=[external["start"]]
    check(masks==["cache"])
    costs=[]
    for i in range(10):
        vals=batch(data,p,35+21*i//10,35+21*(i+1)//10)
        costs.append([int(v) for v in (vals**2).sum(1)])
    seen=Counter()
    for label,indices,losses in external["trace"]:
        for idx,v in zip(indices,losses,strict=True):
            check(v==costs[idx][NAMES.index(label)])
            seen[idx]+=1
    def total(key,a,b):
        return sum(row[NAMES.index(key)] for row in costs[a:b])
    for parent,name in external["moves"]:
        check(parent in masks)
        if total(name,0,6)<total(parent,0,6):
            masks.append(name)
    check(masks==external["accepted"])
    check(min(masks,key=lambda k:total(k,6,10))==external["external"])
    check([seen[i] for i in range(10)]==z["paid"]["counts"])
    check(sum(seen.values())==z["paid"]["calls"])
    check(sum(seen[i]*n for i,n in enumerate(z["paid"]["sizes"]))==z["paid"]["reads"])
    train=batch(data,p,35,47)
    valid=batch(data,p,47,56)
    # Raw Q10 residuals multiplied by the full grid. No score/distance identity used.
    t=((SPACE@train)**2).sum(1)
    v=((SPACE@valid)**2).sum(1)
    allowed=np.array([all(not w[j] or label in masks for j,label in enumerate(NAMES)) for w in GRID])
    def single(key):
        return [6*int(n==key) for n in NAMES]
    extras={key:single(key) for key in NAMES}
    extras["E"]=single(min(masks,key=lambda k:total(k,6,10)))
    extras["R"]=single(min(masks,key=lambda k:total(k,0,10)))
    return t,v,allowed,extras


def best(raw,center,mask):
    pen=0 if center is None else ((SPACE-center)**2).sum(1)*S**2
    return int(np.argmin(np.where(mask,raw+pen,1<<60)))


def select(item,option):
    t,v,allowed,extras=item
    i=best(t,option,allowed)
    saved=int(v[-1]-v[i])
    return dict(center=option,proposed=GRID[i],used=GRID[i] if saved>0 else GRID[-1],
                saved=saved,accepted=saved>0,grid=int(allowed.sum()))


def evaluate(p,samples,weights,ref,answer):
    table={}
    for h,w,x,z in SUPPORT:
        k=h,w,x,z
        row={label:sum(i*j for i,j in zip(u,p[k],strict=True)) for label,u in weights.items()}
        row["Jeffreys"]=S+2*S*(x+z)
        row["hard"]=D*x if x==z else 4608
        table[k]=row
    check({label:value(wire([row[label] for row in table.values()]))
           for label in next(iter(table.values()))}==ref)
    losses=Counter()
    altered=Counter()
    worst=Counter()
    forecast=[]
    truths=[]
    for day,k,y in samples:
        if day>=56:
            h,w,x,z=k
            out=table[k]
            forecast.append([day-56,h,w,x,z,out])
            truths.append([day-56,h,y])
            for label,a in out.items():
                err=(a-D*y)**2
                losses[label]+=err
                altered[label]+=int(a!=out["new"])
                worst[label]=max(worst[label],(out["new"]-D*y)**2-err)
    check(value(wire(forecast))==answer["forecast"] and value(wire(truths))==answer["labels"])
    check(dict(losses)==answer["loss"] and dict(altered)==answer["changes"] and dict(worst)==answer["worst"])
    check(len(truths)==answer["n"])
    return dict(losses)


def run(ab,c,path,result):
    check(value(path.read_bytes())=="756e0bd0184ee733b1f732fd6a4ec7bdfb5a0ea9f68606299ad2267b7e9c10c5")
    plan=json.loads(path.read_bytes())
    ref=json.loads(result.read_bytes())
    stamps={**plan["manifest"],**ref["manifest"]}
    effects={}
    carry={}
    total=0
    for s in SITES:
        past=np.zeros(len(GRID),dtype=np.int64)
        prev=U
        for gen,entry in enumerate(plan["track"][s],1):
            g=str(gen)
            items=load(ab,c,s,gen,stamps)
            lengths=Counter(day for day,k,y in items)
            check(all(lengths[j]>0 for j in range(21,77)))
            check([lengths[j] for j in range(21,35)]==entry["counts"]["A"])
            check([lengths[j] for j in range(35,56)]==entry["counts"]["B"])
            check([lengths[j] for j in range(56,77)]==ref["site"][s][g]["per_day"])
            check(sum(entry["counts"]["A"])>=252 and sum(entry["counts"]["B"])>=378)
            check(ref["site"][s][g]["n"]>=378)
            total+=ref["site"][s][g]["n"]
            p=predictions(items)
            case=infer(items,p,entry)
            if gen==1:
                initial=p,items,case
            v=GRID[best(past,U,True)]
            arms={k:select(case,u) for k,u in dict(new=v,previous=prev,reset=U,pure=None,
                                                   shuffle=v[1:]+v[:1]).items()}
            check(arms==entry["selection"]["arms"])
            current=dict(case[3],**{k:r["used"] for k,r in arms.items()})
            check(current==entry["selection"]["used"])
            effects[s,g]=evaluate(p,items,current,entry["maps"],ref["site"][s][g])
            old=entry["retention"]
            restore={k:select(initial[2],u) for k,u in (("new",v),("previous",prev))}
            check(restore==old["arms"])
            w={k:r["used"] for k,r in restore.items()}
            carry[s,g]=evaluate(initial[0],initial[1],w,old["maps"],ref["retention"][s][g])
            past+=case[0]
            check(GRID[best(past,U,True)]==entry["selection"]["successor"])
            prev=v
    def score(sheet,out,g,drop=None):
        use=[z for (s,i),z in sheet.items() if s!=drop and (g is None or i==g)]
        scores={key:sum(item[key] for item in use) for key in use[0]}
        check(scores==out["loss"])
        diff={k:x-scores["new"] for k,x in scores.items()}
        check(diff==out["advantage"])
        return diff
    forecast={}
    transfer={}
    retention={}
    for drop in (None,*SITES):
        key=drop or "all"
        t=score(effects,ref["all"][key],None,drop)
        forecast[key]=min((t[k],k) for k in PRIMARY)
        for g in ("1","2","3","4"):
            t=score(effects,ref["rounds"][g][key],g,drop)
            if g!="1":
                transfer[g+"."+key]=min((t[k],k) for k in SECONDARY)
    for g in ("1","2","3","4"):
        retention[g]=score(carry,ref["recall"][g],g)["previous"]
    primary=min(v[0] for v in forecast.values())>0
    passed=min(v[0] for v in transfer.values())>0 and min(retention.values())>=0
    check(ref["coverage"] and ref["forecast"]==primary and ref["transfer"]==passed)
    check(total==ref["all"]["all"]["n"])
    return dict(panels=len(effects),cases=total,grid=len(GRID),forecast=primary,transfer=passed,
                minima=forecast,swaps=transfer,retention=retention,loss_units=D**2,
                input=value(result.read_bytes()),program=value(Path(__file__).read_bytes()))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
