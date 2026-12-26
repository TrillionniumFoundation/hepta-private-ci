"""Remove quantization and then conditional slack, maintaining common cost and risk criteria."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import survival as s
from ..student_teacher_recovery import fit as prior

a,f,check,r,t,HERE,G=s.a,s.f,s.check,s.r,s.t,s.HERE,s.G
m=r.prior
TAGS=("binned","rate","expected","exact")
FILES=("PLAN.md","__init__.py","survival.py","survival.cc","test_survival.py","fit.py","test_fit.py",
       "../student_teacher_recovery/fit.py","../student_teacher_recovery/model.py",
       "../student_teacher_recovery/selection.json","../student_teacher_recovery/audit.json",
       "../student_teacher_pollution/worst.cc","../student_teacher_adaptive/risk.py",
       "../student_teacher_adaptive/risk.cc","../student_teacher_lag/verify.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def verify_anchor():
    baseline=m.b.read("recovery","selection")
    certified=m.b.read("recovery","audit")
    root=prior.HERE/"selection.json"
    check(baseline["files"]==prior.identity() and certified["selection"]==sha256(root.read_bytes()).hexdigest())
    check(baseline["goal"]==r.PRIMARY)
    return baseline


def width_tables(fn,control,inputs,totals,cases,baseline):
    scenario=inputs["scenario"]
    tail=a.read(totals)
    @lru_cache(None)
    def ordinary(c):
        return s.horizon(control,scenario,c,r.ZERO)
    @lru_cache(None)
    def gate(step,rule):
        return s.second(totals,tail,rule,ordinary(477)[30-step],ordinary(477)[29-step])
    second=f.add(r.ONE,ordinary(477)[28])
    check(second==baseline["bounds"]["0"]["second"])
    rows={}
    failures=[]
    for key,case in cases.items():
        rates=[gate(tick,tuple(rule)) for tick,rule in enumerate(case["rule"],1)]
        info=s.profile(case,inputs,rates,fn,ordinary(477))
        bill=info["value"]
        main=(100*case["risk"][1]+G-1)//G
        check(1<=main<=5)
        reserved=f.product(second,[main*G//100]*2)
        costs=dict(binned=reserved,rate=info["coarse"],expected=bill)
        limits={}
        @lru_cache(None)
        def curved(width):
            return s.horizon(control,scenario,width,bill)
        for label in TAGS:
            def test(cap):
                if label=="exact":
                    expense=s.exposure(curved(cap))
                else:
                    expense=f.add(s.exposure(ordinary(cap)),costs[label])
                return s.worst(expense,second)
            low=limits.get(previous,{}).get("cap",1) if limits else 1
            cap=s.target(test,low)
            if cap is None:
                failures.append([key,label])
                break
            old=test(477)
            check(old[1]<=8*G or old[0]>8*G)
            limits[label]=dict(cap=cap,original=old,selected=test(cap),adjacent=test(cap+1))
            check(limits[label]["selected"][1]<=8*G<limits[label]["adjacent"][0])
            if label=="binned":
                check(baseline["bounds"][str(main)]["cap"]==cap)
            previous=label
        if len(limits)!=len(TAGS):
            continue
        check(all(limits[x]["cap"]<=limits[y]["cap"] for x,y in zip(TAGS,TAGS[1:])))
        rows[key]=dict(m=key[0],offset=key[1],risk=case["risk"],bin=main,rounded=reserved,
                       rates=rates,backup=info,limits=limits)
        if key[0]==9:
            print("widths",key[1],len(rows),len(failures),file=sys.stderr,flush=True)
    return rows,failures


def annotate(items):
    counts={tag:sum(1 for row in items if row["limits"][tag]["original"][0]>8*G) for tag in TAGS}
    benefits={}
    for old,current in zip(TAGS,TAGS[1:]):
        advances=[row["limits"][current]["cap"]-row["limits"][old]["cap"] for row in items]
        benefits[current]=dict(more=sum(v>0 for v in advances),largest=max(advances),total=sum(advances))
    return dict(fail_original=counts,benefits=benefits)


def sweep(inputs,cases,widths):
    @lru_cache(None)
    def duration(index,cap):
        row=inputs["rows"][index]
        tails=f.f.l.survival(f.f.l.backward(row,cap,62),a.E)
        return [f.span(f.f.l.total(tails,n)) for n in range(63)]
    @lru_cache(None)
    def stage(key,cap,n):
        return {name:r.branches(cases[key]["timing"][name],duration(i,cap),n)
                for i,name in enumerate(r.NAMES)}
    cache={}
    counts={tag:dict(total=0,pressure=0,computed=0,eligible=0) for tag in TAGS}
    tables={}
    for label in TAGS:
        candidates=[]
        record=counts[label]
        for left,first in cases.items():
            for right,second in cases.items():
                if left[0]+right[0]>10:
                    continue
                for mode in r.MODES:
                    record["total"]+=1
                    risk=r.risk(first["risk"],second["risk"],mode)
                    if risk["any"][1]>G//20:
                        check(risk["any"][0]>G//20)
                        continue
                    record["pressure"]+=1
                    if mode==r.RETIRED and right not in widths:
                        continue
                    limit=widths[right]["limits"][label]["cap"] if mode==r.RETIRED else r.CAP
                    record["computed"]+=1
                    index=left,right,mode,limit
                    if index not in cache:
                        begin=stage(left,limit,64)
                        finish=stage(right,r.CAP,32)
                        stats=r.trade(begin,finish,mode)
                        name=f"{mode}-{left[0]}-{right[0]}-{left[1]}-{right[1]}"
                        cache[index]=dict(key=name,mode=mode,m1=left[0],h1=left[1],m2=right[0],h2=right[1],
                                          first=first["rule"],second=second["rule"],r1=first["risk"],
                                          r2=second["risk"],risk=risk,life=dict(cap=limit),**stats)
                    item=cache[index]
                    if item["laws"]["one"]["active"][0]<60*G:
                        check(item["laws"]["one"]["active"][1]<60*G)
                        continue
                    if item["resource"][0]<0:
                        check(item["resource"][1]<0)
                        continue
                    record["eligible"]+=1
                    candidates.append(item)
        check(record["total"]==2*45*len(r.OFFSETS)**2)
        ranks,picks=prior.leaderboard(candidates)
        tables[label]=dict(ranks=ranks,picks=picks)
        print(label,record,ranks["combined"]["main"],file=sys.stderr,flush=True)
    return tables,counts


def run(raw,packet):
    source=identity()
    start=t.start()
    baseline=verify_anchor()
    inputs=m.init_inputs(raw,packet)
    _,totals,_,_=m.prev.audit.read(raw,packet)
    clock=dict(prepare=t.elapsed(start))
    with r.margin.a.compiled() as (fn,meta),s.compiled() as (control,fee):
        mark=t.start()
        cases=prior.menus(inputs,totals,fn)
        clock["admission"]=t.elapsed(mark)
        mark=t.start()
        widths,uncertain=width_tables(fn,control,inputs,totals,cases,baseline)
        clock["widths"]=t.elapsed(mark)
    mark=t.start()
    summary=annotate(widths.values())
    tables,counts=sweep(inputs,cases,widths)
    clock["sweep"]=t.elapsed(mark)
    if not uncertain:
        previous=json.loads(json.dumps(tables["binned"]))
        check(previous["ranks"]==baseline["ranks"])
        for key,pick in previous["picks"].items():
            origin=baseline["picks"][key]
            check(origin["life"]["cap"]==pick["life"]["cap"])
            check(dict(pick,life=origin["life"])==origin)
    check(source==identity())
    clock["total"]=t.elapsed(start)
    return dict(grid=G,pressure=s.Q0,pressure_scale=s.D,goal=r.PRIMARY,files=source,ordinary=meta,
                continuation=fee,uncertain=uncertain,summary=summary,counts=counts,
                widths=list(widths.values()),tables=tables),clock


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
