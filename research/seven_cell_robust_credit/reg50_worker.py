"""The same frozen task-level computation in a standalone or resident process."""
from functools import lru_cache
from pathlib import Path
import os
import sys

from fremont_daily import NAMES,engine,optimize
from lineage_arithmetic import load
from lineage_rule import D,fit,predict,ratio
from lineage_source import GEN,check,digest,wire
from metro_codec import lookup,seal
from metro_mix import SUPPORT
from reg49_native import pack
from reg50_bridge import Driver
from reg50_source import SITES,sample
from reg50_step import load as load_step
from time import perf_counter_ns,process_time_ns


def clock():
    return process_time_ns(),perf_counter_ns()


def charge(total,start):
    for j,t in enumerate(clock()):
        total[j]+=t-start[j]


def setup(mode,wheel,native,extra,lib,signature):
    if mode=="E":
        return engine(wheel),ratio,Driver(lib,signature),None
    keep,rate,loss=load(native)
    other,step,quant=load_step(extra)
    check(keep and other)
    return None,rate,Driver(lib,signature,(loss,step,quant)),(keep,other)


def execute(mode,binding,allphases,times):
    module,operation,driver,keep=binding
    check((keep is None)==(mode=="E"))
    seals=[]
    for s in SITES:
        prior=[]
        archive={}
        for g in GEN:
            start=clock()
            phase=allphases(s,g)
            charge(times["input"],start)
            start=clock()
            rate=lru_cache(maxsize=256)(operation)
            model=fit(phase["A"])
            heads={k:predict(model,k,rate) for k in SUPPORT}
            check(rate.cache_info().currsize<=205)
            rate.cache_clear()
            data=pack(heads,phase["B"])
            charge(times["fit"],start)
            start=clock()
            if mode=="E":
                def meter(tag,i):
                    j=NAMES.index(tag)
                    return driver.measure(data,i,j)
                pick,record=optimize(module,2026,NAMES[0],meter,"E")
                count=[i for k,indices,values in record["trace"] for i in indices]
            else:
                record,last,path,table=driver.run(data,prior)
                count=[i for i,j,q in record]
            charge(times["query"],start)
            start=clock()
            state=None
            if mode=="E":
                j=NAMES.index(pick)
                table=[6*ps[j] for ps in heads.values()]
            else:
                if mode=="N":
                    prior.append(last)
                state=[digest(prior),digest(last),path]
            charge(times["update"],start)
            start=clock()
            archive[g]=seal(table)
            # Force every version through fixed-width reconstruction after each update.
            saved=[lookup(archive[j]) for j in range(1,g+1)]
            row=saved[-1]
            results=[[i,h,b,x,z,row[8*h+4*b+2*x+z]] for i,day in enumerate(phase["C"])
                     for h,b,x,z,y in day]
            charge(times["output"],start)
            labels=[r[-1] for d in phase["C"] for r in d]
            squared=sum((D*y-r[-1])**2 for r,y in zip(results,labels,strict=True))
            seals.append([s,g,archive[g][0],len(count),sum(48+24*int(i==9) for i in count),
                          digest(record),state,len(results),digest(results),squared,digest(saved)])
    return dict(mode=mode,seals=seals)


def clockbook():
    return {k:[0,0] for k in ("setup","input","fit","query","update","output")}


def run(mode,ab,c,wheel,native,extra,lib,sig):
    check(mode in ("E","N","R") and len(os.sched_getaffinity(0))==1)
    start=clock()
    times=clockbook()
    ready=setup(mode,wheel,native,extra,lib,sig)
    charge(times["setup"],start)
    answer=execute(mode,ready,lambda s,g:sample(ab,s,g,c)[0],times)
    return dict(**answer,timing=times)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],*map(Path,sys.argv[2:8]),sys.argv[8])))
