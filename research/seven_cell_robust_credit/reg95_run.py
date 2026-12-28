"""Collect numeric results separately from per-host clocks."""
from collections import Counter
from time import process_time_ns as now
from pathlib import Path
import json,sys
from reg93_memory import rows,restore
from reg93_plan import ORIGINAL,EXTRA
from reg93_edit import edit
from reg93_run import reference
from reg94_gate import bounds,load
from reg95_core import WIDTHS,SEEDS,STOP,adapt,train,inspect
from lineage_source import check,wire,digest


def count(obj):
    return obj["old"]+obj["new"]+sum(obj["gate"]["counts"],[])


def pair(fn,seed,width,n,idx,clocks):
    sample=rows(seed)[:n]
    group=sorted(sample[:24])+sorted(sample[24:])
    parent=restore(train(group[:24],seed,width))
    base=parent.parameters_digest()
    before=sum(parent.read(k)["value"]==v for k,v,e in group[:24])
    order=["candidate","control","exact"]
    for name in order[idx:]+order[:idx]:
        t=now()
        if name=="candidate":
            c,stats=adapt(group,seed,parent)
        elif name=="control":
            if n==32:
                ctrl,eq=edit(group,seed,parent)
                check(ctrl is not None)
            else:
                ctrl=train(group,seed,width,parent)
        else:
            exact=reference(group)
        clocks[name]+=now()-t
    stored=json.loads(exact)
    check(len(stored)==n and all(stored[k]==[v,[e]] for k,v,e in group))
    check(base==parent.parameters_digest() and c.catalog==ctrl.catalog)
    check(c.training_receipt["initial_parameters"]==ctrl.training_receipt["initial_parameters"])
    runs=[]
    for name,model in (("candidate",c),("control",ctrl)):
        t=now()
        result=inspect(model,group,fn)
        clocks[name+"_verify"]+=now()-t
        runs.append(result)
    trial,other=runs
    passed=trial["passed"] and stats["gap"]>=STOP
    return [seed,before,stats["turns"],round(stats["gap"]*10**6),round(stats["delta"]*10**6),
            round(stats["dual"]*10**6),None if stats["upper"] is None else round(stats["upper"]*10**6),
            int(passed),int(other["passed"]),trial["gate"]["peak"],other["gate"]["peak"],
            trial["gate"]["mac"],trial["gate"]["pairs"],count(trial),count(other),
            round(eq["change"]*10**6) if n==32 else None,digest([base,c.parameters_digest(),ctrl.parameters_digest()])]


def profile(results):
    def column(j):
        return [r[j] for r in results]
    def add(j):
        return list(map(sum,zip(*column(j),strict=True)))
    return dict(n=len(results),parent_old=sum(column(1)),passed=sum(column(7)),control=sum(column(8)),
                attempts=sum(column(2)),max_turns=max(column(2)),peaks=[max(column(i)) for i in [9,10]],
                mac=2*sum(column(11)),pairs=2*sum(column(12)),candidate=add(13),other=add(14),
                unsatisfied=[r[0] for r in results if not r[7]],source=digest(results))


def run(folder):
    handles=[]
    fn=load(folder,handles)
    summary=dict(boundary=bounds(*fn))
    timing={}
    specs=[("small",32,32,ORIGINAL+EXTRA)]+[(str(w),40,w,SEEDS) for w in WIDTHS]
    for key,n,width,seeds in specs:
        clock=Counter()
        data=[pair(fn,s,width,n,j%3,clock) for j,s in enumerate(seeds)]
        with Path("reg95_"+key+".json").open("xb") as f:
            f.write(wire(data))
        summary[key]=profile(data)
        timing[key]=dict(clock)
    with Path("reg95_timing.json").open("xb") as f:
        f.write(wire(timing))
    return summary


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
