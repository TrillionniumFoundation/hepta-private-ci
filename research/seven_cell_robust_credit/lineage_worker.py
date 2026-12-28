"""One fresh worker per implementation and run. No score or previous lock input."""
import os
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

from fremont_daily import NAMES,engine,optimize
from lineage_source import GEN,SITES,check,digest,events,show,wire


def clocks():
    return (process_time_ns(),perf_counter_ns())


def elapsed(a):
    return [t-b for t,b in zip(clocks(),a,strict=True)]


def setup(kind,folder):
    global blocks,fit,keys,ratio,predict
    from lineage_rule import blocks,fit,keys,ratio,predict
    if kind in ("E","D"):
        return None,ratio,None
    from lineage_rule import cost
    if kind in ("L","K"):
        from lineage_arithmetic import load
        return load(folder)
    if kind=="H":
        from lineage_hia import load
        return load(folder)
    if kind=="V":
        from lineage_fast import batch
        return None,ratio,batch()
    check(kind in ("P","J"))
    return None,ratio,cost


def search(mode,group,record,penalty,center,state):
    from lineage_rule import BASE,GRID,PARENT,choose,loss,table,vec
    t,v=table(record,group,NAMES)
    updated=vec(state,t)
    if mode=="V":
        return penalty(t,v,updated,center)
    action=choose(t,v,center,penalty)
    future=min(GRID,key=lambda w:loss(updated,w,BASE,penalty))
    return action["used"],future,updated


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
    check(mode in ("E","P","H","V","L","D","J","K") and len(os.sched_getaffinity(0))==1)
    init=clocks()
    keep,op,reduce=setup(mode,native)
    if mode in ("D","J","K"):
        from lineage_schedule import schedule
        module=None
    else:
        module=engine(wheel)
    registry=digest([show(ab,"AB"),show(c,"C")])
    timing={"load":elapsed(init)}
    seals={}
    for site in SITES:
        state=(0,)*21
        center=(1,)*6
        for g in GEN:
            code=site+str(g)
            start=clocks()
            phases=events(ab,site,g,c)
            model=fit(phases["A"])
            allp={}
            def sample(row):
                key=row[:4]
                if key not in allp:
                    allp[key]=predict(model,key,op)
                return allp[key],row[-1]
            group=blocks([[sample(row) for row in day] for day in phases["B"]])
            build=elapsed(start)
            query=clocks()
            def measure(name,i):
                j=NAMES.index(name)
                return sum((p[j]-1024*y)**2 for p,y in group[i])
            if module is None:
                chosen,record=schedule(NAMES,measure,2026)
            else:
                chosen,record=optimize(module,2026,NAMES[0],measure,"E")
            ge=elapsed(query)
            update=clocks()
            if mode in ("E","D"):
                w=tuple(6*int(chosen==n) for n in NAMES)
                transfer=None
            else:
                w,center,state=search(mode,group,record,reduce,center,state)
                transfer=digest([center,state])
            refine=elapsed(update)
            stamp=clocks()
            seq=serve(model,phases["C"],w,op)
            end=elapsed(stamp)
            timing[code]=dict(fit=build,query=ge,update=refine,output=end)
            y=[row[-1] for day in phases["C"] for row in day]
            loss=sum((row[-1]-6144*label)**2 for row,label in zip(seq,y,strict=True))
            labels=sum(len(group[i]) for _,indices,_ in record["trace"] for i in indices)
            seals[code]=dict(trace=digest(record),query_labels=labels,used=w,transfer=transfer,
                             n=len(seq),forecast=digest(seq),loss=loss)
    return dict(mode=mode,timing=timing,manifest=registry,seals=seals)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(sys.argv[1],*map(Path,sys.argv[2:]))))
