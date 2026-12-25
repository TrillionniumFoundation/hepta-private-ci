"""External outcome process. Only complete sealed outputs may be evaluated."""
import sys
from pathlib import Path
import math
from math import fsum
from collections import defaultdict
from struct import unpack
import json
import os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from owner_protocol import N,Case,check,frozen,load,PRIVATE


def probability(y,mask,event):
    blocks=[(0,4),(4,8),(8,33),(33,43)]
    def value(t):
        q=1.
        check(len(t)==4,"product")
        for j,(v,(a,b)) in enumerate(zip(t,blocks)):
            check(len(v)==b-a and min(v)>=0. and abs(fsum(v)-1.)<1.e-12,"marginal")
            if j==0:
                check(all(not x or (mask>>i)&1 for i,x in enumerate(v)),"prefix")
            q*=fsum(x for i,x in enumerate(v) if (event>>(i+a))&1)
        return q
    prob=y["prior"]
    check(prob>=1./64 and y["mask"]==mask and mask>0,"origin mass")
    check(abs(prob+fsum(d[0] for d in y["terms"])-1.)<1.e-12,"total")
    prior=(event&mask).bit_count()/mask.bit_count()
    for a,b in blocks[1:]:
        prior*=((event>>a)&((1<<(b-a))-1)).bit_count()/(b-a)
    total=prob*prior
    for part in y["terms"]:
        check(0<=part[0]<=1.,"mixture weight")
        total+=part[0]*value(part[1:])
    check(0.<total<=1.+1.e-13,"event")
    return total


def transform(x,b):
    return x-b*(math.hypot(x-.6,.35)-.35)


def reverse(z,b):
    # Numerically invert instead of reusing the evaluator's closed form.
    low,high=-1.,1.
    while transform(low,b)>z:
        low*=2.
    while transform(high,b)<z:
        high*=2.
    for _ in range(80):
        x=(low+high)/2.
        if transform(x,b)<z:
            low=x
        else:
            high=x
    return (low+high)/2.


def recursive(paths,quality):
    idx=range(len(paths))
    child=None
    for t in (3,2,1,0):
        groups=defaultdict(list)
        for i,(tokens,bin) in enumerate(paths):
            groups[tokens[:t+1],bin if t==3 else 4].append(i)
        current=[None]*len(paths)
        for (tokens,_),rows in groups.items():
            b=.75 if tokens[-1]&1 else .15
            mass=fsum(transform(quality[i][t],b) for i in rows)
            if child is not None:
                mass+=(3-t)*fsum(transform(child[i],b) for i in rows)
            v=reverse(mass/(len(rows)*(4-t)),b)
            for i in rows:
                current[i]=v
        child=current
    return reverse(fsum(transform(child[i],.45) for i in idx)/len(paths),.45)


def score(folder,name,act,digest,cold=False):
    case=Case(folder,name,act)
    meta,results=json.loads(load(case.prediction,digest))
    check(meta==case.meta and len(results)==N,"action")
    scale=unpack("<4f",load(case.inputs/"scale.bin",case.manifest["files"]["scale.bin"]))
    labels=case.data("labels.bin",PRIVATE)
    signals=load(case.inputs/"measure.bin",case.manifest["files"]["measure.bin"]) if case.action else None
    paths=[]
    quality=[]
    for i,((bin,sent,rows),signal,target) in enumerate(zip(results,case.public(),labels,strict=True)):
        check(len(rows)==4 and (bin==signals[case.start+i] if case.action else bin==4 and sent==0),"paid")
        paths.append((signal[:4],bin))
        cumulative=[0]*4
        net=[]
        for t,y in enumerate(rows):
            mask=(signal[t]>>1)&15
            m=probability(y,mask,target[0])
            check(len(y["terms"])==t+1 and len(y["levels"])==3 and
                  all(-2.e-7<=x<=1.+2.e-7 for x in y["levels"]),"dimensions")
            units=y["units"]
            check(len(units)==4 and all(type(u)==int and u>=0 for u in units),"orders")
            cumulative=[x+v for x,v in zip(cumulative,units)]
            check(all(x<=c<<20 for x,c in zip(cumulative,(4,8,8,16))) and
                  (1<<20)<=y["remaining"]==(1<<24)-sum(cumulative),"capital")
            for j,term in enumerate(y["terms"]):
                check(term[0]==rows[j]["units"][0]*63/(1<<28),"text weight")
            err=[-math.log(m)/scale[0]]
            err+=[(z-q)**2/s for z,q,s in zip(y["levels"],target[1:],scale[1:])]
            cost=(sum(cumulative)/(1<<24)+(0.,.25,.5,1.)[t]+(case.action*case.fee if t>=2 else 0))/256.
            net.append(1.-fsum(err)/8.-max(err)/2.-cost)
        quality.append(net)
    ce=recursive(paths,quality)
    raw=round((.5+math.atan(ce)/math.pi)*(1<<32))
    info=json.dumps([digest,case.meta,ce,raw,sum(d[1] for d in results)],allow_nan=False).encode()
    if cold:
        check(info==case.score.read_bytes(),"recovered score differs")
    else:
        frozen(case.score,info)
    return raw


if __name__=="__main__":
    os.umask(0o077)
    check(sys.argv[5] in ("run","cold"),"operation")
    print(score(*sys.argv[1:5],sys.argv[5]=="cold"))
