"""Paid fixed-horizon policy for two cutoffs from a single ratio statistic."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import power as p
from ..student_teacher_survey import gate as g

HERE,t,check=p.HERE,g.t,g.check
HISTORY,PERIODS,DRIFT,POP=g.N,g.K,g.DROP,g.POP
R,OFF=p.OUT,g.OFF
FILES=("PLAN.md","fit.json","power.json","power.py","price.py","test_price.py",
       "../student_teacher_survey/gate.py","../student_teacher_slope/selection.json",
       "../student_teacher_separate/price.json","../student_teacher_pilot/price.json")


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def levels(fit,drop,n,k,cost,positive):
    cuts={}
    for key in (75,90):
        if key+drop>100 or k*64*positive[key]<=cost:
            cuts[key]=OFF
            continue
        least=p.threshold(n,p.point(fit["upper"],Q(key+drop,100)))
        check(min(fit["score"])*n<least<OFF)
        cuts[key]=least if least<=max(fit["score"])*n else OFF
    check(OFF in cuts.values() or cuts[75]<cuts[90])
    return cuts


def risks(fit,n,population,cut):
    if cut==OFF:
        return Q(0),Q(0)
    prior=Q(population,100)
    u,v=p.point(fit["upper"],prior),p.point(fit["inverse"],prior)
    upper=p.probability(p.exponent(u,n,cut,False)[1])
    miss=p.probability(p.exponent(v,n,cut,True)[1])
    check(0<=R-miss<=upper<=R)
    return Q(R-miss,R),Q(upper,R)


def value(policy,fit,n,k,shift,cost,cuts):
    record=[]
    for true in POP:
        first=risks(fit,n,true,min(cuts.values()))
        high=risks(fit,n,true,cuts[90])
        new=max(Q(true-shift,100),Q(0))
        s,u=[g.score(policy,key,new) for key in (75,90)]
        if cuts[75]==OFF:
            check(first==high)
            s=u
        if true<=75+shift:
            check(first[1]<=Q(1,1024))
        if true<=90+shift:
            check(high[1]<=Q(1,1024))
        gain=g.robust(s,u,first,high)-cost/(64*k)
        record.append([g.floor(x) for x in (*first,*high,gain)])
    return record


def invoice(size,n,fit,policy,tree,digest):
    wire,cpu,cost=g.bill(n,size,tree)
    positive=g.preflight(policy)
    receipt=bytes.fromhex(fit["packet"])
    cuts={}
    gains=cases=possible=0
    for k in PERIODS:
        stages={}
        for shift in DRIFT:
            gate=levels(fit,shift,n,k,cost,positive)
            control=g.HEADER.pack(9,shift,n,k,gate[75],gate[90])+receipt
            check(len(control)==166)
            digest.update(control)
            possible+=int(min(gate.values())!=OFF)
            paid=[g.floor(positive[key]-cost/(64*k)) if gate[key]!=OFF else None for key in (75,90)]
            sample=value(policy,fit,n,k,shift,cost,gate)
            stages[shift]=dict(cuts=list(gate.values()),net=paid,power=sample)
            gains+=sum(x[-1]>0 for x in sample)
            cases+=len(sample)
        cuts[k]=stages
    return dict(wire=str(wire),cpu=str(cpu),fee=str(cost),application=cuts,
                needed={tag:64*(cost//(benefit*4096)+1) for tag,benefit in positive.items()},
                positive=gains,possible=possible,scenarios=cases)


def comparison(grid,earlier):
    prior=earlier["results"]
    summary={}
    for name in ("positive","calibrated","joint"):
        item=prior[name]["304"]["grid"]
        above=equal=below=both=opened=closed=0
        for n in HISTORY:
            for k in PERIODS:
                for shift in DRIFT:
                    old=item[str(n)]["application"][str(k)][str(shift)]["power"]
                    now=grid[n]["application"][k][shift]["power"]
                    for previous,current in zip(old,now,strict=True):
                        x=previous[-1]
                        y=current[-1]
                        above+=y>x
                        below+=y<x
                        equal+=y==x
                        both+=int(y>0 and x>0)
                        opened+=int(y>0 and x<=0)
                        closed+=int(y<=0 and x>0)
        check(above+below+equal==875)
        summary[name]=dict(greater=above,equal=equal,less=below,both=both,gained=opened,lost=closed)
    return summary


def run():
    start=t.start()
    files=identity()
    fit=read("fit")
    bounds=read("power")
    check(bounds["files"]["fit.json"]==files["fit.json"])
    first=bounds["product"]["first"]
    nset=sorted({*HISTORY,*([first] if first is not None else [])})
    data={}
    policy=read("../student_teacher_slope/selection")
    rate=Q(read("../student_teacher_pilot/price")["tree"])
    for size in (0,166,304):
        digest=sha256()
        records={n:invoice(size,n,fit,policy,rate,digest) for n in nset}
        gains=sum(records[n]["positive"] for n in HISTORY)
        check(sum(records[n]["scenarios"] for n in HISTORY)==875)
        data[size]=dict(records=records,positive=gains,config=digest.hexdigest())
    prior=read("../student_teacher_separate/price")
    matches=comparison(data[304]["records"],prior)
    check(files==identity())
    return dict(files=files,options=data,histories=nset,extra=first,grid=R,scenarios=POP,
                columns=prior["columns"],comparison=matches),dict(total=t.elapsed(start))


if __name__=="__main__":
    result,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
