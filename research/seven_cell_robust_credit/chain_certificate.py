"""Certify both linked-chain optima from exact loss moments and two explicit witnesses."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from lineage_rule import BASE,GRID,PAIRS,PARENT,S
from lineage_source import check,digest,wire

# Lexicographic indices. These are hindsight certificates, never deployed policies.
FIRST=((17,4,17),(69,51,4),(447,33,13))
EVERY=((338,409,10),(363,408,10),(363,418,16))
INITIAL=GRID.index(BASE)
P=GRID.index(PARENT)
PERM=[GRID.index(v[1:]+v[:1]) for v in GRID]


def response(data):
    w=np.array(GRID,dtype=np.int64)
    products=np.column_stack([w[:,i]*w[:,j] for i,j in PAIRS])
    matrix=np.column_stack([6*w,-products])
    d=(np.sum(w*w,1)[:,None]-2*w@w.T+np.sum(w*w,1))*S*S
    values=[]
    controls=[]
    for site in data["sites"]:
        one=[]
        baseline=[]
        for row in data["table"][site]:
            t,v,y=[matrix@row[name] for name in ("train","valid","future")]
            proposed=np.argmin(t+d,axis=1)
            used=np.where(v[proposed]<v[P],proposed,P)
            no=int(t.argmin())
            one.append(y[used])
            baseline.append(int(y[no] if v[no]<v[P] else y[P]))
        values.append(one)
        controls.append(baseline)
    return np.array(values),controls


def gap(a):
    return min(a[0]+a[1],a[0]+a[2],a[1]+a[2])


def replay(values,controls,steps):
    def losses(g,v):
        return [int(values[i,g,u]) for i,u in enumerate(v)]
    last=(INITIAL,)*3
    events=[]
    for g,new in enumerate(steps,1):
        chosen=losses(g,new)
        rivals=[losses(g,last),losses(g,(INITIAL,)*3),[r[g] for r in controls],
                losses(g,[PERM[u] for u in new])]
        tests=[gap([x-y for x,y in zip(r,chosen,strict=True)]) for r in rivals]
        held=[sum(losses(j,last))-sum(losses(j,new)) for j in range(g)]
        events.append(dict(index=new,loss=sum(chosen),margins=tests,retention=held))
        last=new
    return dict(events=events,worst=min(min(e["margins"]) for e in events))


def classes(values,controls,g,i):
    f=values[i,g]
    rows=np.stack([f[INITIAL]-f,controls[i][g]-f,f[PERM]-f,*values[i,:3]],axis=1)
    groups=Counter(map(tuple,rows.tolist()))
    return np.array(list(groups),dtype=np.int64),np.array(list(groups.values()),dtype=np.int64)


def verify_cut(values,controls,threshold):
    start=int(values[:,0,INITIAL].sum())
    scans=[]
    for g in range(1,4):
        (a,an),(b,bn),(c,cn)=[classes(values,controls,g,i) for i in range(3)]
        pair=b[:,None,:]+c[None,:,:]
        mult=bn[:,None]*cn[None,:]
        best=-10**16
        count=0
        scores=[]
        for x,n in zip(a,an,strict=True):
            # Sum of all three minus their maximum gives the smallest pair sum.
            trio=x+pair
            worst=(trio[:,:,:3]-np.maximum(x[:3],np.maximum(b[:,None,:3],c[None,:,:3]))).min(2)
            best=max(best,int(worst.max()))
            eligible=(worst>=threshold)&(trio[:,:,3]<=start)
            if g!=1:
                eligible&=trio[:,:,4]<=scans[0]["bound"]
            if eligible.any():
                count+=int(n*mult[eligible].sum())
                which=trio[:,:,4 if g==1 else 5][eligible]
                scores.append(int(which.min() if g==3 else which.max()))
        check(count>0)
        bound=min(scores) if g==3 else max(scores)
        scans.append(dict(count=count,bound=bound,static=best))
    check(scans[1]["bound"]<scans[2]["bound"])
    return dict(threshold=threshold,start=start,scans=scans)


def run(raw,device=None):
    check(sha256(raw).hexdigest()=="23baea1fd2b951e0d40d218ce340fd459e0f2cdfb6f142effaa88d321bc3f3b1")
    data=json.loads(raw)
    values,controls=response(data)
    limited=replay(values,controls,FIRST)
    strict=replay(values,controls,EVERY)
    check(all(t["retention"][0]>=0 for t in limited["events"]))
    check(all(min(t["retention"])>=0 for t in strict["events"]))
    check(strict["worst"]>0)
    cut=verify_cut(values,controls,strict["worst"]+1)
    check(limited["worst"]==cut["scans"][2]["static"])
    cut.update(inputs=digest(data),grid=digest(GRID))
    if device is not None:
        check(wire(cut)==wire(json.loads(device)["result"]))
    return dict(first=limited,every=strict,upper=cut)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*(Path(p).read_bytes() for p in sys.argv[1:]))))
