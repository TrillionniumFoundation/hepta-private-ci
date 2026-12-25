"""Predeclared balanced follow-up and separate equal-prior benchmark."""
from collections import Counter
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import improver as imp

L=imp.L
R=L//3
A=L//2
BAD=2*L+1


def require(ok):
    if not ok:
        raise ValueError("reference discrepancy")


def check(entry):
    valid=0
    for r in range(1,10):
        # Every nonempty interval and every legal count of reflected pairs.
        ranges=[(i,j,j-i+1) for i in range(2*r+1) for j in range(i,2*r+1)]+[(0,0,0)]
        for i,j,n in ranges:
            for k in range(2*r+2):
                if not n+k:
                    continue
                # Any k opposite pairs have identical sums of locations.
                # Their contribution to squared loss differs only by a constant.
                def objective(a):
                    return sum((a-u)**2 for u in range(i-r,j-r+1))*int(n>0)+2*k*a*a, abs(a)
                ref=min(range(-r,r+1),key=objective)
                require(entry(i,j,n,k,r)-r==ref)
                valid+=1
    malformed=[(0,0,0,0,1),(0,0,2,1,1),(0,3,4,1,1),(2,1,1,1,1),(0,0,1,4,1),
               (1,1,0,1,1),(0,0,1,0,0),(0,0,1,1,L+1)]
    for pos in range(5):
        args=[0,0,1,1,1]
        args[pos]=2**64-1
        malformed.append(tuple(args))
    for row in malformed:
        require(entry(*row)==BAD)
    return {"enumeration":valid,"malformed":len(malformed)}


def interval(obs):
    return max(-R,int(max(obs))-A),min(R,int(min(obs))+A)


def baseline(record,entry,step,counts):
    # Both methods see only observations. One is privileged by model knowledge.
    x=record[np.abs(record)!=L]
    lo,hi=interval(x)
    n=max(hi-lo+1,0)
    if len(x)==7:
        k=0
        agree=True
    else:
        require(len(x)==8)
        transformed=np.concatenate((-x[:4],x[4:]))
        a,b=interval(transformed)
        other=interval(-transformed)
        require(other==(-b,-a))
        k=max(b-a+1,0)
        agree=int(x[:4].sum())*int(x[4:].sum())>0
    require(n+2*k>0)
    got=entry(lo+R if n else 0,hi+R if n else 0,n,k,R)-R
    # Rational value of the sum of all feasible integer targets divided by mass.
    total=(lo+hi)*n//2
    mean=Fraction(total,n+2*k)
    signed=[int(mean),int(mean)+1,int(mean)-1]
    require(got==min(signed,key=lambda a:(abs(mean-a),abs(a))))
    counts["posterior"]+=1
    if not agree:
        return got,0
    counts["conditional_step"]+=1
    response=step(L,len(x),int(x.sum())+len(x)*L,0,2,2*L)-L
    return got,response


def generation(rng):
    groups=[imp.data(rng,48,t) for t in range(4)]
    return tuple(np.concatenate(a,axis=0) for a in zip(*groups,strict=True))


def trial(seed,estimate,step,counts):
    rng=np.random.default_rng(seed)
    old,new=generation(rng),generation(rng)
    dev=(old,tuple(np.concatenate(pair) for pair in zip(old,new,strict=True)))
    log=[]
    result=imp.recursive(step,dev,0,imp.START,log)
    extras={key:imp.fixed_program(step,dev,key) for key in ("archive","fixed","flat")}
    require(result==extras["flat"][1] and extras["flat"][2]==log[1]["candidate_sse"])
    programs={"frozen":imp.START,"generation_one":extras["flat"][0],"recursive":result,
              **{k:r[1] for k,r in extras.items()}}
    calibrated,slope=imp.calibrate(dev[1])
    losses={}
    for index,family in enumerate(imp.FAMILIES):
        x,y=imp.data(rng,256,index)
        info=imp.summaries(x)
        target={k:imp.predict(step,info,np.zeros_like(y),p) for k,p in programs.items()}
        n,total=info[calibrated]
        target["calibrated"]=slope*total/n
        target["hold"]=np.zeros_like(y)
        target["privileged"],target["conditional"]=np.asarray(
            [baseline(item,estimate,step,counts) for item in x]).T
        losses[family]={name:float((((a-y)/L)**2).mean()) for name,a in target.items()}
    return {"seed":seed,"path":log,"loss":losses}


def study(folder):
    path=(folder/"symmetric_location.so").resolve(strict=True)
    estimate=ct.CDLL(str(path)).symmetric_location
    estimate.argtypes=[ct.c_uint64]*5
    estimate.restype=ct.c_uint64
    step=imp.load(folder/"credit.so")
    counts=Counter()
    edges=check(estimate)
    records=[trial(seed,estimate,step,counts) for seed in range(882001,882033)]
    means={}
    for name in (*imp.METHODS,"conditional","privileged"):
        means[name]=np.asarray([[r["loss"][f][name] for f in imp.FAMILIES] for r in records])
    gap=means["recursive"]-means["conditional"]
    paired=gap.mean(axis=1)
    half=float(imp.CRITICAL*paired.std(ddof=1)/np.sqrt(len(records)))
    avg=float(paired.mean())
    return {"library":sha256(path.read_bytes()).hexdigest(),"edge_checks":edges,"native_reference":dict(counts),
            "development_and_base_kernel_calls":len(records)*(4*9*(192+384)+6*4*256),
            "means":{k:float(v.mean()) for k,v in means.items()},"primary":avg,
            "primary_t95":[avg-half,avg+half],"by_family":dict(zip(imp.FAMILIES,gap.mean(axis=0).tolist())),
            "positive":int((paired>0).sum()),"negative":int((paired<0).sum()),
            "flat_mismatches":0,"supports_fixed_rule":avg-half>0,"records":records}


if __name__=="__main__":
    print(json.dumps(study(Path(sys.argv[1])),allow_nan=False,sort_keys=True,separators=(",",":")))
