"""Estimate marginal experience value under the fixed procurement contract."""

import argparse
import os
import time

import numpy as np

import archive_pair as ap
import cohorts
import evaluate as ev
import exposures
import grading
import holdout as h
import independent
import outcome_table as risk
import panel
import study as s


DIFFS={"S1_S0":("S1","S0"),"W1_W0":("W1","W0"),
       "S0_B":("S0","B"),"W0_B":("W0","B"),"W1_S1":("W1","S1"),
       "S1_B":("S1","B"),"W1_B":("W1","B"),"W0_S0":("W0","S0")}
OUT=ap.OUT/"observed"
VERSION=s.OUT/"examination.json"


def generate(pin,admission,seed):
    lock=ap.read(pin)
    models=lock["models"][seed]["models"]
    now=time.process_time()
    previous=ev.table(seed,s.sha(VERSION))[0]
    records={}
    for stage in ("old_B","fifth"):
        raw=(cohorts.open_bank(s.DATA,s.OUT,"B",panel.OLD) if stage=="old_B"
             else panel.verified(admission))
        confirmed={}
        base=None
        for key in ap.KEYS:
            reuse=stage=="old_B" and key in ("B","S1","W1")
            if reuse:
                actual=previous[key[0]]
            else:
                actual=ev.measure(raw,ap.path(seed,key),models[key])
            if base is None:
                base=actual
            if (not np.array_equal(actual["quality"][:,1:],base["quality"][:,1:])
                or not np.array_equal(actual["sizes"][:,1:],base["sizes"][:,1:])):
                raise ArithmeticError("non-text drift")
            archive=h.pack(OUT/stage/seed/(key+".npz"),actual)
            confirmed[key]=dict(model=models[key],reuse=reuse,archive=archive,
                                bytes=int(actual["sizes"].sum()),files=int(actual["sizes"].size))
        records[stage]=confirmed
    summary=dict(records=records,admission=admission,lock=pin,seed=seed,source=s.sha(__file__),
                 evaluation=s.sha(ev.__file__),cpu=time.process_time()-now)
    print(h.save(OUT/(seed+".json"),summary),seed,summary["cpu"],flush=True)


def policy(stage,raw,runs):
    base=h.group(raw,s.ASSETS)
    req,seen,mass=exposures.assignments(len(raw["labels"]))
    y=raw["labels"][req//2,req%2]
    base.update(request=req,seen=seen,prob=mass,label=y)
    n=len(base["root"])
    draws=np.random.default_rng(814751).integers(12,size=(32768,12))
    multi=np.vstack([np.ones(12,dtype=int),np.stack([(draws==i).sum(1) for i in range(12)],axis=1),
                     1-np.eye(12,dtype=int)])
    if not np.array_equal(multi[1:32769],risk.resamples(12,32768,814751)):
        raise ValueError("resampling")
    idx=np.array([panel.PEOPLE.index(a) for a in base["actor"]])*16+base["root"]*4+base["signal"]
    count=np.bincount(idx,minlength=192).reshape(12,16)
    seed_results={}
    score={}
    delta={}
    err=0.
    for seed,record in runs.items():
        results={}
        predictions={}
        changes={}
        values={}
        for k,spec in record["records"][stage].items():
            data=h.bundle(OUT/stage/seed/(k+".npz"),spec["archive"])
            q=data["quality"][:,:4]
            if (not np.array_equal(q[:,0],data["words"]==y) or spec["files"]!=data["sizes"].size
                or spec["bytes"]!=int(data["sizes"].sum())):
                raise ArithmeticError("file results")
            metrics,_,a=ev.sample(base,data,multi)
            # Reconstruct each charge and conditional moment in actor order.
            intensity=.5*q.sum(1)+2*q.min(1)-np.tile([0,1/32,1/32],len(q)//3)
            z=(1-np.exp(-intensity))*.25
            w=np.stack((z[::3],(z[1::3]+7*z[2::3])/8),axis=1).reshape(-1)
            totals=np.bincount(idx,weights=w,minlength=192).reshape(12,16)
            other=independent.recompute(totals,count,multi)
            err=max(err,float(abs(a-other).max()))
            values[k]=a
            predictions[k]=data["words"]
            results[k]=dict(J=metrics["J"],word=metrics["quality"][0],net=metrics["net"])
        for k,(x,t) in DIFFS.items():
            xl=predictions[x]
            tl=predictions[t]
            diff=xl!=tl
            changes[k]=dict(
                J=float(values[x][0]-values[t][0]),disagree=int(diff.sum()),
                different_mass=float(mass@diff),gained_mass=float(mass@((xl==y)&diff)),
                lost_mass=float(mass@((tl==y)&diff)),word=float(mass@((xl==y)*1-(tl==y)*1)/n),
            )
            delta.setdefault(k,[]).append(values[x]-values[t])
        delta.setdefault("interaction",[]).append((values["W1"]-values["W0"])-(values["S1"]-values["S0"]))
        seed_results[seed]=dict(values=results,differences=changes)
    if err>1.e-13:
        raise ArithmeticError("risk reconstruction")
    for k,data in delta.items():
        v=np.mean(data,axis=0)
        a,b=np.quantile(v[1:32769],[.025,.975],method="linear")
        if abs(a-independent.percentile(v[1:32769],.025))>1.e-15:
            raise ArithmeticError("lower quantile")
        score[k]=dict(mean=float(v[0]),interval=[float(a),float(b)],
                      deletion=[float(v[32769:].min()),float(v[32769:].max())],
                      passed=bool(a>0) if k in ("S1_S0","W1_W0") and stage=="fifth" else None)
    return dict(delta=score,seed_results=seed_results,requests=n,observations=len(y),
                error=err,checked=len(multi)*15)


def summarize(pin,admission):
    lock=ap.read(pin)
    records={}
    totals=dict(files=0,bytes=0,old_reused=0,cpu=0.)
    for seed,spec in lock["models"].items():
        r=h.read(OUT/(seed+".json"))
        if (
            r["admission"]!=admission or r["seed"]!=seed or r["lock"]!=pin
            or r["source"]!=s.sha(__file__) or r["evaluation"]!=s.sha(ev.__file__)
            or set(r["records"])!={"fifth","old_B"}
        ):
            raise ValueError("reader")
        totals["cpu"]+=r["cpu"]
        records[seed]=r
        for group in r["records"].values():
            if spec["models"]!={k:v["model"] for k,v in group.items()}:
                raise ValueError("pairing")
            for trial in group.values():
                if trial["reuse"]:
                    totals["old_reused"]+=trial["files"]
                else:
                    totals["files"]+=trial["files"]
                    totals["bytes"]+=trial["bytes"]
    result=dict(lock=pin,admission=admission,draw=814751,older=s.sha(ap.OLD),
                paired={k:s.sha(OUT/(k+".json")) for k in records},
                source=s.sha(__file__),reader=s.sha(ev.__file__),direct=s.sha(independent.__file__),
                totals=totals,fifth=policy("fifth",panel.verified(admission),records),
                old_B=policy("old_B",cohorts.open_bank(s.DATA,s.OUT,"B",panel.OLD),records))
    print(h.save(ap.OUT/"effects.json",result),totals,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pin")
    p.add_argument("admission")
    p.add_argument("seed",nargs="?",choices=s.PARENTS)
    x=p.parse_args()
    os.umask(0o077)
    generate(x.pin,x.admission,x.seed) if x.seed else summarize(x.pin,x.admission)
