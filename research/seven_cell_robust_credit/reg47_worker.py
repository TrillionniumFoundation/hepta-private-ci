"""Fresh execution without lock files. All methods pay for table construction and version reads."""
from pathlib import Path
import os
import sys
from time import perf_counter_ns,process_time_ns

from fremont_daily import NAMES,engine,optimize
from lineage_rule import D,blocks,fit,predict,ratio
from lineage_source import GEN,WEEK,check,digest,wire
from metro_codec import lookup,seal
from metro_mix import SUPPORT,ZERO,advance,combine,distribute,evaluate
from reg47_source import SITES,dates,events,name,read


def clock():
    return process_time_ns(),perf_counter_ns()


def charge(total,start):
    for j,t in enumerate(clock()):
        total[j]+=t-start[j]


def history(ab,c,s,g):
    # No need to load the older experiment's mask for the full-calendar route.
    t=dates(g,"AB")[0]
    d=read(ab/name(s,g,"AB"),s,g,"AB")[0]
    diff=sorted(abs(v-d[q-WEEK]) for q,v in d.items() if q<t+3*WEEK and q-WEEK in d)
    check(diff)
    threshold=diff[(3*len(diff)-1)//4]
    d.update(read(c/name(s,g,"C"),s,g,"C")[0])
    return events((t,d,None,(len(diff),threshold)),False,False,True)[0]


def run(mode,ab,c,wheel,native,extra,lib,signature):
    check(mode in ("E","N","R") and len(os.sched_getaffinity(0))==1)
    start=clock()
    times={k:[0,0] for k in ("setup","input","fit","query","update","output")}
    if mode=="E":
        module=engine(wheel)
        rate=ratio
    else:
        from lineage_arithmetic import load
        from metro_mix import load as load_mix
        from nyc_stream import bind,panel
        keep,rate,penalty=load(native)
        more,mass,quant=load_mix(extra)
        check(keep and more)
        driver,fn,f=bind(lib,signature,penalty)
    charge(times["setup"],start)
    seals=[]
    for s in SITES:
        prior=ZERO
        archive={}
        for g in GEN:
            start=clock()
            phase=history(ab,c,s,g)
            charge(times["input"],start)
            start=clock()
            model=fit(phase["A"])
            heads={k:predict(model,k,rate) for k in SUPPORT}
            groups=blocks([[(heads[r[:4]],r[4]) for r in day] for day in phase["B"]])
            charge(times["fit"],start)
            start=clock()
            check(all(groups))
            if mode=="E":
                def meter(tag,i):
                    j=NAMES.index(tag)
                    return sum((p[j]-1024*y)**2 for p,y in groups[i])
                pick,record=optimize(module,2026,NAMES[0],meter,"E")
                count=[i for k,indices,values in record["trace"] for i in indices]
            else:
                item=panel(groups,driver)
                record=item["trace"]
                count=[i for i,j,q in record]
            charge(times["query"],start)
            start=clock()
            state=None
            if mode=="E":
                j=NAMES.index(pick)
                table=[6*ps[j] for ps in heads.values()]
            else:
                b,w=combine(distribute(prior,mass),item["used"])
                if mode=="N":
                    prior=advance(prior,item)
                    state=digest(prior)
                table=evaluate(heads.values(),b,w,quant)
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
            seals.append([s,g,archive[g][0],len(count),sum(len(groups[i]) for i in count),
                          digest(record),state,len(results),digest(results),squared,digest(saved)])
    return dict(mode=mode,timing=times,seals=seals)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],*map(Path,sys.argv[2:8]),sys.argv[8])))
