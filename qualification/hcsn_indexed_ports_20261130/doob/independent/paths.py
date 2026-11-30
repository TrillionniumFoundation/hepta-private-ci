"""Euler--Brownian-bridge and drift-score check independent of the PDE."""
import json
from pathlib import Path
import numpy as np

A=.45
ETA=3.
REFERENCE_P=np.array([.49268721441406027,.21623281987576828,.06264995780132493])
REFERENCE_G=np.array([.016610692918198756,.01203425601501952,.0048612508771017])


def campaign(steps,batches,per_batch,seed):
    dt=1/steps
    refractory=round(.08*steps)
    assert np.isclose(refractory*dt,.08)
    sd=A*np.sqrt(dt)
    agg=np.zeros((3,3))
    rng=np.random.default_rng(seed)
    for _ in range(batches):
        x=np.full(per_batch,.35)
        resume=np.zeros(per_batch,int)
        counts=np.zeros(per_batch,int)
        score=np.zeros(per_batch)
        hits=np.zeros((per_batch,3),bool)
        flags=np.zeros((per_batch,3))
        for i in range(steps):
            idx=np.flatnonzero((resume<=i)&(counts<3))
            if not len(idx):break
            v=x[idx]
            # Evaluate drift and derivative directly, without h-transform laws.
            y=np.exp(v)
            h=y+(1+ETA)/y
            beta=A*A*(y-(1+ETA)/y)/h
            derivative=-2*A*A/(h*h)
            z=rng.normal(size=len(idx))
            nxt=v+beta*dt+sd*z
            score[idx]+=derivative*np.sqrt(dt)*z/A
            crossprob=np.exp(-2*v*np.maximum(nxt,0)/(sd*sd))
            hit=(nxt<=0)|(rng.random(len(v))<crossprob)
            x[idx]=nxt
            contact=idx[hit]
            level=counts[contact]
            hits[contact,level]=True
            flags[contact,level]=score[contact]
            counts[contact]+=1
            x[contact]=.24
            resume[contact]=i+1+refractory
        agg[0]+=hits.sum(0)
        agg[1]+=flags.sum(0)
        agg[2]+=(flags*flags).sum(0)
    n=batches*per_batch
    p,g=agg[0]/n,agg[1]/n
    se_p=np.sqrt(p*(1-p)/(n-1))
    se_g=np.sqrt((agg[2]/n-g*g)/(n-1))
    return {"steps":steps,"paths":n,"seed":seed,"p":p.tolist(),"grad":g.tolist(),
            "p_se":se_p.tolist(),"grad_se":se_g.tolist(),
            "zscore_against_pde_p":((p-REFERENCE_P)/se_p).tolist(),
            "zscore_against_pde_grad":((g-REFERENCE_G)/se_g).tolist()}


def main():
    result=[campaign(400,8,20000,77031),campaign(800,8,20000,88041)]
    Path("path_results.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result))


if __name__=="__main__":
    main()
