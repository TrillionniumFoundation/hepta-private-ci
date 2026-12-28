"""Alternate cold worker. E delegates to the original external implementation."""
from pathlib import Path
import os
import sys

from lineage_rule import GRID,PARENT,blocks,fit,inputs
from lineage_source import GEN,check,digest,wire
from nyc_source import SITES,events
from nyc_worker import charge,clock,run as original,serve


def run(mode,ab,c,wheel,native,library,signature):
    if mode=="E":
        return original("E",ab,c,wheel,native)
    check(mode in ("N","R") and len(os.sched_getaffinity(0))==1)
    start=clock()
    times={k:[0,0] for k in ("setup","input","fit","query","update","output")}
    from lineage_arithmetic import load
    from nyc_stream import Learner,bind,panel
    keep,rate,penalty=load(native)
    check(keep)
    driver,fn,f=bind(library,signature,penalty)
    charge(times["setup"],start)
    seals=[]
    for s in SITES:
        if mode=="N":
            learner=Learner()
        for g in GEN:
            start=clock()
            phases=events(ab,s,g,c)
            charge(times["input"],start)
            start=clock()
            model=fit(phases["A"])
            groups=blocks(inputs(model,phases["B"],rate))
            charge(times["fit"],start)
            start=clock()
            item=panel(groups,driver,mode=="R")
            record=item["trace"]
            count=[i for i,j,q in record]
            charge(times["query"],start)
            start=clock()
            state=None
            if mode=="N":
                decision=learner.step(item)
                state=digest(decision)
                weights=GRID[decision["selected"]]
            elif item["empty"]:
                weights=PARENT
            else:
                weights=GRID[item["selected"]]
            charge(times["update"],start)
            start=clock()
            results=serve(model,phases["C"],weights,rate)
            charge(times["output"],start)
            labels=[r[-1] for d in phases["C"] for r in d]
            squared=sum((6144*y-r[-1])**2 for r,y in zip(results,labels,strict=True))
            seals.append([s,g,GRID.index(weights),len(count),sum(len(groups[i]) for i in count),
                          digest(record),state,len(results),digest(results),squared])
    return dict(mode=mode,timing=times,seals=seals)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],*map(Path,sys.argv[2:7]),sys.argv[7])))
