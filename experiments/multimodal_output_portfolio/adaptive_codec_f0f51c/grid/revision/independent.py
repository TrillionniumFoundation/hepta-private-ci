"""Reconstruct the 60 seed/method evaluations from explicit charged outcomes."""

import argparse
from collections import Counter
import os
from pathlib import Path

import numpy as np

import assess
import holdout as h
from test_settle import direct


def fractions(record):
    n=np.asarray(record["counts"])
    x=sum(np.asarray(histo,dtype=float)*int(ticket)
          for histo,ticket in zip(record["histograms"],record["tickets"],strict=True))
    return x/(2**32*n[:,None])


def choices(base,plans,seed):
    common=fractions(plans["market"])
    who=str(seed)
    for arm in ("HP","HS","FP","RP"):
        yield "market",arm,who+arm,common
    name=who+"HP"
    for units,strategies in plans["heads"][name].items():
        for mode,assignment in strategies.items():
            yield units,mode,name,fractions(assignment)
        voice=np.zeros((4,83))
        voice[:,4]=1.
        yield units,"voice",name,voice
        if units=="4":
            switch=base["disagree"][base["root"]==0]&1
            for mode,freq in (
                ("always_voice",0.),("always_text",1.),("dev_mix",65/298),
                ("fixed_mix",sum(switch.tolist())/len(switch)),
            ):
                pi=fractions(strategies["D"])
                if seed!=131:
                    pi[0]=0
                    pi[0,18]=freq
                    pi[0,32]=1-freq
                yield units,mode,name,pi


def recompute(mass,counts,multiples):
    # Equivalent subtraction of squared conditional totals. Zero cell mass
    # contributes exactly zero. Use participant multiplicities for both levels.
    numerator=(multiples@mass).reshape(-1,4,4)
    denom=(multiples@counts).reshape(-1,4,4)
    total=denom.sum(2)
    term=(numerator-numerator*numerator/denom.clip(min=1)).sum(2)
    return (term-term*term/total.clip(min=1)).sum(1)/total.sum(1)


def percentile(x,prob):
    a=sorted(x.tolist())
    k=(len(a)-1)*prob
    lo=int(k)
    return a[lo]+(k-lo)*(a[lo+1]-a[lo])


def run(out,version,reference):
    if h.rg.sha(out/"scores.json")!=reference or h.rg.sha(out/"policies.json")!=version:
        raise ValueError("input digest")
    panel=h.read(out/"scores.json")
    plans=h.read(out/"policies.json")
    base=assess.load(out,"base",version)[0]
    actors=h.rg.c.GROUPS["final"]
    n=len(actors)
    draws=np.random.default_rng(619327).integers(n,size=(32768,n))
    weights=np.empty((32769,n),dtype=np.int64)
    weights[0]=1
    for i in range(n):
        weights[1:,i]=(draws==i).sum(1)
    oracle=h.bundle(out/"paired.npz",panel["paired"])
    groups=np.array([actors.index(i) for i in base["actor"]])
    labels=16*groups+4*base["root"]+base["signal"]
    counts=np.bincount(labels,minlength=n*16).reshape(n,16)
    if (
        not np.array_equal(counts,oracle["actor_count"])
        or not np.array_equal(weights[1:],oracle["weights"])
    ):
        raise ArithmeticError("sampling")
    errors=Counter()
    values={}
    checks=0
    for j,seed in enumerate((17,71,131)):
        cache={}
        for family,mode,name,pi in choices(base,plans,seed):
            if name not in cache:
                cache[name]=assess.load(out,name,version)[0]
            seen={**base,"signal":base["disagree"]} if mode=="D" else base
            x=direct(seen,cache[name],family,pi)
            mass=np.bincount(labels,weights=x[:,0],minlength=n*16).reshape(n,16)
            stat=x[:,1:].mean(0)
            actual=recompute(mass,counts,weights)
            v=panel["comparisons"][family]["methods"][mode]
            tag=family+"_"+mode
            d=abs(stat-oracle[tag+"_metrics"][j])
            for k,err in (
                ("actor_mass",abs(mass-oracle[tag+"_actor_mass"][j]).max()),
                ("metrics",d[:-1].max()),("file_size",d[-1]),
                ("value",abs(actual[0]-v["J_seeds"][j])),
            ):
                errors[k]=max(errors[k],float(err))
            checks+=1
            values.setdefault((family,mode),[]).append(actual)
    contrasts=0
    for family,record in panel["comparisons"].items():
        for name,expected in record["differences"].items():
            anchor,target=(name.split("_minus_") if "_minus_" in name else (record["anchor"],name))
            delta=np.array(values[family,anchor])-np.array(values[family,target])
            avg=delta.mean(0)
            a=avg[1:]
            err=max(
                abs(avg[0]-expected["difference"]),
                abs(percentile(a,.01)-expected["one_sided"]),
                abs(percentile(a,.025)-expected["interval"][0]),
                abs(percentile(a,.975)-expected["interval"][1]),
            )
            errors["quantile"]=max(errors["quantile"],float(err))
            if int((a>0).sum())!=expected["positive_draws"]:
                raise ArithmeticError(("positive draws",family,name))
            contrasts+=1
    if checks!=60 or any(v>(1e-7 if k=="file_size" else 1e-11) for k,v in errors.items()):
        raise ArithmeticError((checks,errors))
    result=dict(
        seed_policies=checks,contrasts=contrasts,requests=checks*len(groups),
        draw_count=32768,recomputed_J=32769*checks,maximum_errors=dict(errors),
        source=h.rg.sha(Path(__file__)),paths=h.rg.sha(Path(direct.__code__.co_filename)),
        policy=version,score=reference,
    )
    print(h.save(out/"independent.json",result),result,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("version")
    p.add_argument("reference")
    os.umask(0o077)
    run(**vars(p.parse_args()))
