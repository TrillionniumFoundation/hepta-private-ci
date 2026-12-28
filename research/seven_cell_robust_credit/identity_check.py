"""Independent full-weight check of the final-center reduction for exact retention."""
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path
import sys

import numpy as np

from lineage_rule import BASE,GRID,PAIRS,PARENT,S,loss
from lineage_source import check,wire


def determinant(t):
    d=[[0]*6 for _ in range(6)]
    for (i,j),v in zip(PAIRS,t[6:],strict=True):
        d[i][j]=d[j][i]=v
    a=[[Fraction(d[i][0]+d[0][j]-d[i][j]) for j in range(1,6)] for i in range(1,6)]
    # Elimination with reference head zero. The JS implementation uses head five.
    for k in range(5):
        check(a[k][k]>0)
        for i in range(k+1,5):
            ratio=a[i][k]/a[k][k]
            for j in range(k,5):
                a[i][j]-=ratio*a[k][j]
    v=prod(a[k][k] for k in range(5))
    check(v.denominator==1)
    return str(v.numerator)


def enumerate_all(data):
    grid=np.array(GRID,dtype=np.int64)
    dist=((grid[:,None]-grid[None,:])**2).sum(2)*S*S
    p=GRID.index(PARENT)
    b=GRID.index(BASE)
    perm=[GRID.index(w[1:]+w[:1]) for w in GRID]
    rows=[]
    for s in data["sites"]:
        site=[]
        for record in data["table"][s]:
            t,v,f=(np.array([loss(record[n],w) for w in GRID],dtype=np.int64)
                   for n in ("train","valid","future"))
            j=(t+dist).argmin(1)
            w=np.where(v[j]<v[p],j,p)
            u=t.argmin()
            site.append((w,f[w],f[u if v[u]<v[p] else p],determinant(record["train"])))
        rows.append(site)
    return rows,b,perm


def verify(raw,certificate):
    check(sha256(raw).hexdigest()=="23baea1fd2b951e0d40d218ce340fd459e0f2cdfb6f142effaa88d321bc3f3b1")
    data=json.loads(raw)
    proof=json.loads(certificate)
    rows,start,perm=enumerate_all(data)
    check(proof["sites"]==data["sites"] and len(rows)==3)
    check(proof["injective"]==[[r[3] for r in site] for site in rows])
    old=[start]*3
    worst=10**16
    for g,event in enumerate(proof["witness"],1):
        current=event["centers"]
        check(len(current)==3 and all(type(i) is int and 0<=i<len(GRID) for i in current))
        gaps=[]
        for site,prev,j,w in zip(rows,old,current,event["weights"],strict=True):
            check(all(h[0][prev]==h[0][j] for h in site[:g]))
            deployed,f,pure,_=site[g]
            check(deployed[j]==w)
            gaps.append([int(k-f[j]) for k in (f[prev],f[start],pure,f[perm[j]])])
        margins=[sum(sorted(v)[:2]) for v in zip(*gaps,strict=True)]
        check(event["margins"]==margins)
        worst=min(worst,*margins)
        old=current
    check(len(proof["witness"])==3 and worst==proof["upper"]>0)
    # Keep every eligible center, including repeated four-batch signatures.
    # Do not group before finding the extrema and strictly feasible weights.
    all_ids=[]
    signatures=[]
    margins=[]
    for i,site in enumerate(rows):
        first=site[0][0]
        ids=np.flatnonzero(first==first[start])
        all_ids.append(ids)
        reps=[tuple(int(r[0][j]) for r in site) for j in ids]
        signatures.append(reps)
        check(len(set(reps))==proof["distinct"][i] and len(ids)==proof["remaining"][i])
        margins.append(np.stack([v-f[ids] for _,f,p,_ in site[1:] for v in (f[start],p)],1))
    a,b,c=margins
    keep=set()
    best=set()
    wins=ties=scanned=0
    bc=(b[:,None,:]+c[None,:,:]).min(2)
    for i,x in enumerate(a):
        result=np.minimum(bc,np.minimum((b+x).min(1)[:,None],(c+x).min(1)[None,:]))
        check(result.max()<=worst)
        scanned+=result.size
        for condition,bag in ((result>0,keep),(result==worst,best)):
            for j,k in zip(*np.where(condition),strict=True):
                bag.add(tuple(sig[u] for sig,u in zip(signatures,(i,j,k),strict=True)))
        wins+=int((result>0).sum())
        ties+=int((result==worst).sum())
    check(scanned==prod(proof["remaining"]) and prod(proof["distinct"])==proof["total"])
    check(len(best)==proof["ties"]>0 and len(keep)==proof["eligible"])
    return dict(scanned=scanned,positive=wins,best=ties,upper=worst,
                certificate=sha256(certificate).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify(*(Path(p).read_bytes() for p in sys.argv[1:]))))
