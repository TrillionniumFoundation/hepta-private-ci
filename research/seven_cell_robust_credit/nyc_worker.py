"""Process meter for equal-input NYC tasks. No lock or cached answer inputs."""
import os
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from fremont_daily import NAMES,engine,optimize
from lineage_rule import GRID,PARENT,blocks,fit,inputs,keys,ratio,unit
from lineage_source import GEN,check,digest,wire
from nyc_source import SITES,events


def clock():
    return process_time_ns(),perf_counter_ns()


def charge(total,start):
    for j,t in enumerate(clock()):
        total[j]+=t-start[j]


def serve(model,days,w,rate):
    cache={}
    sequence=[]
    selected=[(j,a) for j,a in enumerate(w) if a]
    for i,day in enumerate(days):
        for h,b,x,z,_ in day:
            k=(h,b,x,z)
            if k not in cache:
                computed={}
                idx=keys(*k)
                def part(j):
                    if j not in computed:
                        a,n=model[j].get(idx[j],(0,0))
                        computed[j]=rate(a,n,1025 if j<4 else part(2*(j-4)))
                    return computed[j]
                cache[k]=sum(part(j)*a for j,a in selected)
            sequence.append([i,h,b,x,z,cache[k]])
    return sequence


def run(mode,ab,c,wheel,native):
    check(mode in ("E","N","R") and len(os.sched_getaffinity(0))==1)
    start=clock()
    times={k:[0,0] for k in ("setup","input","fit","query","update","output")}
    if mode=="E":
        module=engine(wheel)
        rate=ratio
    else:
        from lineage_arithmetic import load
        from nyc_update import Learner,P,PEN,START,ask,panel,score
        keep,rate,penalty=load(native)
        check(keep)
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
            if mode=="E":
                def meter(tag,i):
                    j=NAMES.index(tag)
                    return sum((p[j]-1024*y)**2 for p,y in groups[i])
                if all(groups):
                    pick,record=optimize(module,2026,NAMES[0],meter,"E")
                    count=[i for k,indices,values in record["trace"] for i in indices]
                else:
                    pick,record,count=NAMES[0],None,[]
            elif mode=="N":
                item=panel(groups,penalty)
                record=item["trace"]
                count=[i for i,j,q in record]
            else:
                rows,record=ask(groups) if all(groups) else ([],[])
                count=[i for i,j,q in record]
            charge(times["query"],start)
            start=clock()
            state=None
            if mode=="N":
                decision=learner.step(item)
                state=digest(decision)
                weights=GRID[decision["selected"]]
            elif mode=="E":
                weights=unit(pick,NAMES)
            elif rows:
                t,v=(score([sum(r) for r in zip(*group,strict=True)],penalty)
                     for group in (rows[:6],rows[6:]))
                j=int((t+PEN[START]).argmin())
                weights=GRID[j if v[j]<v[P] else P]
            else:
                weights=PARENT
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
    sys.stdout.buffer.write(wire(run(sys.argv[1],*map(Path,sys.argv[2:]))))
