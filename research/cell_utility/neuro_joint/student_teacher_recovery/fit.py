"""Enumerate two-stage admission plans from old model laws. No simulation inputs."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import model as r

m,a,f,t,G,check=r.prior,r.a,r.f,r.t,r.G,r.check
HERE=Path(__file__).parent
FILES=("PLAN.md","__init__.py","model.py","test_model.py","fit.py","test_fit.py",
       "../student_teacher_lag/model.py","../student_teacher_lag/selection.json",
       "../student_teacher_adaptive/risk.cc","../student_teacher_adaptive/risk.py",
       "../student_teacher_adaptive/verify.py","../student_teacher_recheck/lifetime.cc",
       "../student_teacher_ambiguous/selection.json","../student_teacher_ambiguous/independent.py")


def identity():
    return {x:sha256((HERE/x).read_bytes()).hexdigest() for x in FILES}


def menus(data,totals,fn):
    tail=a.read(totals)
    cases={}
    for offset in r.OFFSETS:
        rule=r.altered(data["choice"]["rule"],offset)
        gates=[a.full_precision(totals,tail,step,r.Q0) for step in rule]
        if offset==0:
            check(gates==data["gates"][:9])
        for limit in range(1,10):
            risk,_=m.margin.a.solve(fn,data["policy"],data["scenario"],data["moves"],
                                      [gate[0] for gate in gates[:limit]],r.Q0)
            timing={name:r.arrivals(first,[gate[1][i] for gate in gates[:limit]])
                    for i,(name,first) in enumerate(zip(r.NAMES,data["arrival"],strict=True))}
            cases[limit,offset]=dict(rule=rule[:limit],risk=risk["interval"],timing=timing)
    return cases


def evaluate(data,cases,bounds):
    @lru_cache(None)
    def durations(index,cap):
        row=data["rows"][index]
        tails=f.f.l.survival(f.f.l.backward(row,cap,62),a.E)
        return [f.span(f.f.l.total(tails,n)) for n in range(63)]
    @lru_cache(None)
    def stage(key,cap,n):
        return {name:r.branches(cases[key]["timing"][name],durations(i,cap),n)
                for i,name in enumerate(r.NAMES)}
    counts={mode:dict(total=0,risk=0,one=0,positive=0) for mode in r.MODES}
    feasible=[]
    for left,initial in cases.items():
        for right,renew in cases.items():
            if left[0]+right[0]>10:
                continue
            for mode in r.MODES:
                record=counts[mode]
                record["total"]+=1
                risk=r.risk(initial["risk"],renew["risk"],mode)
                if risk["any"][1]>G//20:
                    check(risk["any"][0]>G//20)
                    continue
                record["risk"]+=1
                step=0 if mode==r.REJECTED else (100*renew["risk"][1]+G-1)//G
                life=bounds[step]
                check(life["sufficient"][1]<=8*G)
                first=stage(left,life["cap"],64)
                second=stage(right,r.CAP,32)
                stats=r.trade(first,second,mode)
                if stats["laws"]["one"]["active"][0]<60*G:
                    check(stats["laws"]["one"]["active"][1]<60*G)
                    continue
                record["one"]+=1
                if stats["resource"][0]<0:
                    check(stats["resource"][1]<0)
                    continue
                record["positive"]+=1
                name=f"{mode}-{left[0]}-{right[0]}-{left[1]}-{right[1]}"
                feasible.append(dict(key=name,mode=mode,m1=left[0],h1=left[1],m2=right[0],h2=right[1],
                                     first=initial["rule"],second=renew["rule"],r1=initial["risk"],
                                     r2=renew["risk"],risk=risk,life=life,**stats))
    check(all(x["total"]==45*len(r.OFFSETS)**2 for x in counts.values()))
    return counts,feasible


def leaderboard(candidates):
    records={}
    winners={}
    def line(group,use_volume=False):
        if not group:
            return dict(count=0,pick=None)
        best=max(group,key=lambda x:r.priority(x,use_volume))
        key=best["key"]
        winners[key]=best
        measure="minimum" if use_volume else "resource"
        runner=max((x[measure][1] for x in group if x!=best),default=None)
        gap=best[measure][0]-runner if runner is not None else None
        return dict(count=len(group),pick=key,runner_high=runner,gap_lower=gap)
    for mode in (*r.MODES,"combined"):
        group=[x for x in candidates if mode=="combined" or x["mode"]==mode]
        goals={}
        for mark in r.TARGETS:
            keep=[x for x in group if x["minimum"][0]>=mark]
            check(all(x["minimum"][1]<mark or x["minimum"][0]>=mark for x in group))
            goals[mark]=line(keep)
        records[mode]=dict(goals=goals,volume=line(group,True),main=goals[r.PRIMARY]["pick"])
    return records,winners


def run(raw,packet):
    stamp=t.start()
    source=identity()
    data=m.init_inputs(raw,packet)
    _,totals,_,_=m.prev.audit.read(raw,packet)
    anchors=m.b.read("lag","selection")
    check(anchors["files"]==m.identity() and anchors["levels"]["1"]["cap"]==r.CAP)
    anchor=anchors["levels"]["1"]
    previous=dict(resource=anchor["delay"]["resource"],risk=anchor["risk"]["interval"],
                  lifetime=anchor["lifetime"],cap=anchor["cap"],cutoff=anchor["timeout"])
    clock=dict(prepare=t.elapsed(stamp))
    with m.margin.a.compiled() as (kernel,meta),f.a.compiled() as (future,fee):
        start=t.start()
        cases=menus(data,totals,kernel)
        clock["admission"]=t.elapsed(start)
        start=t.start()
        @lru_cache(None)
        def life(cap,n):
            return f.a.lifetime(future,data["scenario"],r.Q0,cap,n)
        bounds={step:r.lifetime(life,step) for step in range(6)}
        check(bounds[0]["first"]==previous["lifetime"])
        clock["lifetime"]=t.elapsed(start)
    start=t.start()
    counts,choices=evaluate(data,cases,bounds)
    output,picks=leaderboard(choices)
    clock["trade"]=t.elapsed(start)
    check(identity()==source)
    clock["total"]=t.elapsed(stamp)
    print(counts,file=sys.stderr)
    for mode,table in output.items():
        print(mode,table["main"],table["volume"]["pick"],file=sys.stderr)
    return dict(files=source,grid=G,pressure=r.Q0,pressure_scale=r.D,goal=r.PRIMARY,
                compiler=meta,kernel=fee,previous=previous,bounds=bounds,counts=counts,
                ranks=output,picks=picks),clock


if __name__=="__main__":
    results,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(results,sort_keys=True,indent=2))
