"""Resident matched execution with a shared packed panel and compiled score interfaces."""
from functools import lru_cache
from pathlib import Path
import os
import sys

from fremont_daily import NAMES,engine,optimize
from lineage_arithmetic import load
from lineage_rule import D,fit,predict,ratio
from lineage_source import GEN,check,digest,wire
from metro_codec import lookup,seal
from metro_mix import SUPPORT,ZERO,load as load_mix
from reg49_native import Driver,pack
from reg47_source import SITES
from reg47_timer import ORDER
from reg47_worker import history,charge,clock


def execute(mode,module,native_rate,driver,allphases):
    times={k:[0,0] for k in ("fit","query","update","output")}
    operation=ratio if mode=="E" else native_rate
    seals=[]
    for s in SITES:
        prior=ZERO
        archive={}
        for g in GEN:
            phase=allphases[s,g]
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
                record,next_prior,table=driver.run(data,prior)
                count=[i for i,j,q in record]
            charge(times["query"],start)
            start=clock()
            state=None
            if mode=="E":
                j=NAMES.index(pick)
                table=[6*ps[j] for ps in heads.values()]
            else:
                if mode=="N":
                    prior=next_prior
                    state=digest(prior)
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
    return dict(mode=mode,seals=seals),times


def run(ab,c,wheel,native,extra,lib,signature):
    legal=sorted(os.sched_getaffinity(0))
    cpu=legal[1] if len(legal)>1 else legal[0]
    os.sched_setaffinity(0,{cpu})
    module=engine(wheel)
    keep,rate,penalty=load(native)
    more,mass,quant=load_mix(extra)
    check(keep and more)
    driver=Driver(lib,signature,penalty,mass,quant)
    common={(s,g):history(ab,c,s,g) for s in SITES for g in GEN}
    before=digest(list(common.values()))
    raw=[]
    seals={}
    for order in (*ORDER,*reversed(ORDER)):
        for mode in order:
            result,t=execute(mode,module,rate,driver,common)
            check(seals.setdefault(mode,result)==result)
            raw.append([mode,t])
    check(digest(seals)=="4a34b18f9730ade540b0c130b317f5ae2d14fa60634c3271309edd3d4806d3f0")
    check(before==digest(list(common.values())))
    return dict(cpu=cpu,outputs=digest(seals),features=before,runs=raw)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:7]),sys.argv[7])))
