"""Certify the largest bootstrap screening endpoint using untouched replicates."""

import argparse
import math
import os

import numpy as np

import cohorts
import evaluate as ev
import holdout as h
import independent
import study as s


def run(admission,exam,sensitivity):
    p=s.OUT/"sensitivity.json"
    source=h.read(p)
    if s.sha(p)!=sensitivity or h.read(ev.BOOK)["admission"]!=admission or s.sha(ev.BOOK)!=exam:
        raise ValueError("study inputs")
    raw=cohorts.open_bank(s.DATA,s.OUT,"B",admission)
    base=h.group(raw,s.ASSETS)
    people=h.rg.c.GROUPS["final"]
    cols=[i for i,a in enumerate(people) if int(np.count_nonzero(raw["actor"]==a))!=128]
    if len(cols)!=1:
        raise ValueError("cluster coverage")
    draws=np.random.default_rng(803411).integers(12,size=(32768,12))
    pure=draws[~(draws==cols[0]).any(1)]
    times=np.column_stack([np.count_nonzero(pure==i,axis=1) for i in range(12)])
    ind=16*np.array([people.index(a) for a in base["actor"]])+base["root"]*4+base["signal"]
    counts=np.bincount(ind,minlength=192).reshape(12,16)
    rank=32767/180
    i=math.floor(rank)
    f=rank-i
    records={}
    worst=0.
    for seed in s.PARENTS:
        tables,_=ev.table(seed,exam)
        values={}
        for k,t in tables.items():
            q=t["quality"][:,:4]
            costs=np.tile([0,1,1],len(raw["labels"]))
            u=(1-np.exp(-.5*q.sum(1)-2*q.min(1)+costs/32))/4
            pay=np.column_stack((u[::3],.125*u[1::3]+.875*u[2::3])).reshape(-1)
            mass=np.bincount(ind,weights=pay,minlength=192).reshape(12,16)
            values[k]=independent.recompute(mass,counts,times)
        records[seed]={}
        for a,b in ev.PAIRS:
            name=a+"_"+b
            v=sorted((values[a]-values[b]).tolist())
            cap=(1-f)*v[i]+f*v[i+1]
            witness=source["methods"][seed][name]["high"]["lower"]
            error=abs(witness-cap)
            if error>1.e-13 or (cap>0)!=(witness>0):
                raise ArithmeticError("unattained upper bound")
            worst=max(error,worst)
            records[seed][name]=dict(neighbors=v[i:i+2],bound=cap,
                                      nonpositive=sum(x<=0 for x in v))
    summary=dict(sensitivity=sensitivity,exam=exam,original=len(draws),unaffected=len(times),
                 ordinal=[i+1,i+2],fraction=f,comparisons=records,error=worst,
                 program=s.sha(__file__),direct=s.sha(independent.__file__))
    print(h.save(s.OUT/"rank.json",summary),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pins",nargs=3)
    os.umask(0o077)
    run(*p.parse_args().pins)
