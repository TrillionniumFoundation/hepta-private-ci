"""Rebuild per-request utility, fields and file bytes from actual paths on train only."""

import argparse
from collections import Counter
import json
import math
import os
from pathlib import Path

import numpy as np

import holdout as h
import menu
import pricing
import report
import settle


def replay(family,j,z,c1,c2):
    if family=="market":
        if j==0:
            return 0,15,0
        first=1 if j<5 else 2
        code=(j-1)%4
        active=bool(first&z)
        if not c1:
            return 0,15,1
        if code not in (1+int(active),3):
            return first,15,1
        return 3 if c2 else first,15,2
    if j<11:
        return 0,[0,1,2,3,4,5,6,8,9,10,12][j],0
    first=(j-11)//36+1
    if not c1:
        return 0,0,1
    pair=(j-11)%36
    k=pair%6 if first&z else pair//6
    if k==5:
        return 3 if c2 else first,0,2
    return first,(0,1,2,4,8)[k],1


def direct(base,actual,family,pi):
    paths={
        (j,z):Counter(replay(family,j,z,i,l) for i in range(8) for l in range(8))
        for j in range(pi.shape[1]) for z in range(4)
    }
    n=len(base["root"])
    out=[]
    for i in range(n):
        b,z=base["root"][i],base["signal"][i]
        scores=[]
        for j in np.flatnonzero(pi[b]):
            values=paths[j,z]
            cost=lambda key:key[2]+(0 if family=="market" else key[1].bit_count())
            held=max(cost(t) for u in range(4) for t in paths[j,u])
            for key,freq in values.items():
                d,mask,tries=key
                charge=cost(key)
                use=[bool(mask&m) for m in (1,2,4,8)]
                choose=[(actual if p else base) for p in use]
                nb=sum(choose[m]["sizes"][i,d,m] for m in range(4))
                q=[
                    choose[m]["quality"][i,d,l]
                    for l,m in enumerate((0,1,2,3,2,3,1,2,3,2))
                ]
                r=math.fsum(q[:4])/8+min(q[:4])/2-charge/128
                utility=(1-math.exp(-4*r))/4
                failed=(tries>d.bit_count())
                if family=="market":
                    addon=[charge,held,tries==2,failed]+[d==k for k in range(4)]
                else:
                    addon=use+[tries,tries>=1,tries==2,failed,charge,held]
                scores.append(np.array([utility,*q,r,*addon,nb])*pi[b,j]*(freq/64))
        out.append(np.sum(scores,axis=0))
    return np.array(out)


def run(folder):
    def open_table(name):
        with np.load(folder/(name+".npz"),allow_pickle=False) as z:
            return dict(z)
    inputs={k:open_table(k) for k in ("HP","HS","FP","RP")}
    base=open_table("base")
    plan={k:h.read(folder/(k+".json"))["plans"] for k in inputs}
    n=np.bincount(base["root"],minlength=4)
    errors=[]
    for family in ("market","rule","event"):
        p=plan["HP"]
        if family=="market":
            tab=p["market"]
            pi=settle.risk.marginal(n,tab)
            outcome=settle.primary(base,inputs["HP"],tab)
        else:
            tab=p[family]["full"]
            pi=pricing.marginal(tab)
            outcome=settle.supplementary(base,inputs["HP"],tab)
        diff=abs(direct(base,inputs["HP"],family,pi)-np.column_stack((outcome.utility,outcome.stats)))
        errors.append([float(diff[:,:-1].max()),float(diff[:,-1].max())])
    # Use a deliberately broad legal mix so that direct decisions include all rules.
    for family in ("market","rule"):
        cost=menu.COST if family=="rule" else settle.contracts.COST
        mat=np.zeros((4,len(cost)),dtype=int)
        mat[:,0]=n
        for j in range(1,len(cost)):
            mat[j%4,0]-=1
            mat[j%4,j]+=1
        rows=dict(counts=n.tolist(),budget=int(n.sum()//(1 if family=="rule" else 2)),
                  histograms=[mat.tolist()],tickets=[2**32])
        pi=mat/n[:,None]
        if family=="rule":
            rows["scope"]="full"
            a=settle.supplementary(base,inputs["HP"],rows)
        else:
            a=settle.primary(base,inputs["HP"],{"allocation":rows})
        diff=abs(direct(base,inputs["HP"],family,pi)-np.column_stack((a.utility,a.stats)))
        errors.append([float(diff[:,:-1].max()),float(diff[:,-1].max())])
    if np.max(np.asarray(errors)[:,0])>1e-11 or np.max(np.asarray(errors)[:,1])>1e-7:
        raise ArithmeticError(errors)
    plan["HO"]=plan["HP"]
    inputs["HO"]=inputs["HP"]
    # Twelve labels here are synthetic group IDs to exercise code, all media are
    # from one training actor. No inference is drawn from these groupings.
    base["actor"]=np.arange(len(base["root"]))//2%12
    one=settle.batch(base,inputs,plan)
    private={}
    result=report.summary(base,list(range(12)),[one]*3,2,private)
    if result["market"]["differences"]["HO_minus_HP"]["interval"]!=[0.,0.]:
        raise ArithmeticError("alias")
    print(json.dumps(dict(
        direct_errors=errors,recomputed_requests=5*len(base["root"]),
        allocation_rules=[len(settle.contracts.MENU),len(menu.RULES)],
        synthetic_groups=12,alias=result["market"]["differences"]["HO_minus_HP"]["interval"],
        bootstrap=len(private["bootstrap"]),
    )))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    os.umask(0o077)
    run(**vars(p.parse_args()))
