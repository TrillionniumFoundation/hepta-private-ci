"""Finite self-modifying proposal rule, with a flattened interpreter as an exact control."""
import argparse
from collections import Counter
from dataclasses import dataclass, asdict
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from check_step import L, load

PENALTIES = (0,)+tuple(1 << i for i in range(13))
FAMILIES = ("stable","switch","transient","corruption")
METHODS = ("hold","frozen","generation_one","recursive","archive","fixed","flat","calibrated")
CRITICAL = 2.039513446396408
SEEDS = range(771001,771033)


@dataclass(frozen=True)
class Program:
    estimator:int
    index:int
    stride:int

    def proposals(self):
        first = min(max(0,self.index-self.stride),len(PENALTIES)-1-2*self.stride)
        indices=[first+i*self.stride for i in range(3)]
        if self.index not in indices:
            # Boundary values can be reached only after reducing stride.
            raise ValueError("incumbent absent")
        return indices

    def successor(self, selection):
        if selection==(self.estimator,self.index):
            return self
        return Program(*selection,max(1,self.stride//2))


START=Program(0,4,3)


def data(rng,n,kind=None):
    label=rng.integers(-(L//3),L//3+1,size=n)
    family=rng.choice(4,n,p=[.3,.5,0,.2]) if kind is None else np.full(n,kind)
    mean=np.broadcast_to(label[:,None],(n,8)).copy()
    mean[family==1,:4]*=-1
    mean[family==2,4:]*=-1
    obs=mean+rng.integers(-L//2,L//2+1,size=(n,8))
    which=np.where(family==3)[0]
    obs[which,rng.integers(0,8,size=len(which))]=rng.choice([-L,L],size=len(which))
    return obs,label


def summaries(x):
    return [(8,x.sum(axis=1)), (6,x.sum(axis=1)-x.min(axis=1)-x.max(axis=1)), (4,x[:,4:].sum(axis=1))]


def predict(entry,info,parent,program):
    count,total=info[program.estimator]
    penalty=PENALTIES[program.index]
    pred=np.fromiter((entry(L+int(p),count,count*L+int(s),0,penalty,2*L)-L
                      for p,s in zip(parent,total,strict=True)), dtype=np.int64, count=len(total))
    # Direct integer solution, independent of the HIA binary's branch logic.
    gap=total-parent*count
    ref=parent+np.sign(gap)*((np.abs(gap)+(count+penalty-1)//2)//(count+penalty))
    if not np.array_equal(pred,ref):
        raise ValueError("native output")
    return pred


def selection(entry,dev,indices,old):
    x,y=dev
    info=summaries(x)
    grid=sorted((k,j) for k in range(3) for j in indices)
    if len(set(grid))!=9 or (old.estimator,old.index) not in grid:
        raise ValueError("budget or incumbent")
    scores=[]
    for key in grid:
        estimate=predict(entry,info,np.zeros_like(y),Program(*key,1))
        total=int(((estimate-y)**2).sum())
        scores.append((total,key!=(old.estimator,old.index),key))
    return min(scores)[2], [item[0] for item in scores]


def recursive(entry,dev,g,program,log):
    indices=program.proposals()
    accepted,scores=selection(entry,dev[g],indices,program)
    new=program.successor(accepted)
    log.append({"generation":g+1,"source":asdict(program),"indices":indices,
                "candidate_sse":scores,"produced":asdict(new)})
    if g==0:
        return recursive(entry,dev,g+1,new,log)
    return new


def fixed_program(entry,dev,method):
    (k,j),_=selection(entry,dev[0],[1,4,7],START)
    p=Program(k,j,1 if (k,j)!=(0,4) else 3)
    if method=="flat":
        if (k,j)==(0,4):
            indices=[1,4,7]
        else:
            indices=[j-1,j,j+1]
    elif method=="fixed":
        indices=[1,4,7]
    elif method=="archive":
        indices=[j]+[b for b in (4,9,0,13) if b!=j][:2]
    else:
        raise ValueError(method)
    (est,idx),scores=selection(entry,dev[1],indices,p)
    result=Program(est,idx,p.stride if (est,idx)==(k,j) else 1)
    return p,result,scores


def calibrate(dev):
    x,y=dev
    scores=[]
    for k,(n,total) in enumerate(summaries(x)):
        obs=total/(n*L)
        y0=y/L
        scale=float(np.clip(np.dot(y0,obs)/np.dot(obs,obs),0,1))
        scores.append((float(((y0-scale*obs)**2).sum()),k,scale))
    return min(scores)[1:]


def trial(entry,seed):
    rng=np.random.default_rng(seed)
    a,b=data(rng,192),data(rng,192)
    dev=(a,tuple(np.concatenate(pair) for pair in zip(a,b,strict=True)))
    record=[]
    child=recursive(entry,dev,0,START,record)
    other={method:fixed_program(entry,dev,method) for method in ("flat","fixed","archive")}
    if not all(asdict(row[0])==record[0]["produced"] for row in other.values()):
        raise ValueError("first generation mismatch")
    if other["flat"][1]!=child or other["flat"][2]!=record[1]["candidate_sse"]:
        raise ValueError("unrolling mismatch")
    k,scale=calibrate(dev[1])
    policies={"frozen":START,"generation_one":other["flat"][0],"recursive":child,
              **{name:v[1] for name,v in other.items()}}
    risks={base:{} for base in ("zero","warm")}
    for t,family in enumerate(FAMILIES):
        x,y=data(rng,256,t)
        info=summaries(x)
        for base,p in (("zero",np.zeros_like(y)),("warm",y//2)):
            actions={name:predict(entry,info,p,op) for name,op in policies.items()}
            actions["hold"]=p
            n,total=info[k]
            actions["calibrated"]=p+scale*(total/n-p)
            if not np.array_equal(actions["flat"],actions["recursive"]):
                raise ValueError("policy predictions differ")
            risks[base][family]={name:float((((actions[name]-y)/L)**2).mean()) for name in METHODS}
    return {"seed":seed,"programs":{name:asdict(op) for name,op in policies.items()},
            "recursive_path":record,"calibration":[k,scale],"loss":risks}


def study(lib):
    entry=load(lib)
    records=[trial(entry,s) for s in SEEDS]
    analysis={}
    for base in ("zero","warm"):
        values=np.array([[[r["loss"][base][fam][k] for k in METHODS] for fam in FAMILIES]
                        for r in records])
        means=values.mean(axis=1)
        contrasts={}
        for name in METHODS:
            diff=means[:,METHODS.index(name)]-means[:,METHODS.index("recursive")]
            avg=float(diff.mean())
            err=float(diff.std(ddof=1)/math.sqrt(len(diff)))
            gaps=(values[:,:,METHODS.index(name)]-values[:,:,METHODS.index("recursive")]).mean(axis=0)
            contrasts[name]={"mean":avg,"t95":[avg-CRITICAL*err,avg+CRITICAL*err],
                             "positive":int((diff>0).sum()),"negative":int((diff<0).sum()),
                             "by_family":dict(zip(FAMILIES,gaps.tolist(),strict=True))}
        analysis[base]={"risk":dict(zip(METHODS,means.mean(axis=0).tolist(),strict=True)),
                        "competitor_minus_recursive":contrasts}
    zero=analysis["zero"]["competitor_minus_recursive"]
    acceptance=(zero["archive"]["t95"][0]>0 and min(zero["archive"]["by_family"].values())>=0
                and zero["calibrated"]["mean"]>0)
    changes=[sum(r["recursive_path"][i]["source"]!=r["recursive_path"][i]["produced"] for r in records)
             for i in (0,1)]
    dist=Counter(tuple(r["programs"]["recursive"][k] for k in ("estimator","index","stride")) for r in records)
    return {"library":sha256(lib.read_bytes()).hexdigest(),"seeds":len(records),"changed":changes,
            "final_programs":[[*k,v] for k,v in sorted(dist.items())],"flat_mismatches":0,
            "search_candidate_rows_per_arm_per_seed":9*(192+384),
            "calibration_candidate_rows_per_seed":3*384,
            "native_calls":len(records)*(4*9*(192+384)+6*2*4*256),
            "recommend":acceptance,"analysis":analysis,"records":records}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("native",type=Path)
    args=parser.parse_args()
    print(json.dumps(study(args.native),allow_nan=False,sort_keys=True,separators=(",",":")))
