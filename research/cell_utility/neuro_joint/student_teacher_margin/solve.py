"""Bracket a fixed policy's usable contamination level before proposing any revision."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from ..student_teacher_discrete import refine as prior

b,t,G,check=prior.B,prior.t,prior.G,prior.check
a,f,LEVEL,D=b.a,b.f,b.Q0,b.a.D
HERE=Path(__file__).parent
FILES=("PLAN.md","HORIZON.md","__init__.py","solve.py","test_solve.py",
       "../student_teacher_adaptive/selection.json","../student_teacher_adaptive/risk.cc",
       "../student_teacher_adaptive/risk.py","../student_teacher_adaptive/menu.py",
       "../student_teacher_recheck/selection.json","../student_teacher_recheck/lifetime.cc",
       "../student_teacher_discrete/selection.json","../student_teacher_discrete/audit.json",
       "../student_teacher_duo/selection.json","../student_teacher_pollution/results.json")


def identity():
    return {name:sha256((HERE/name).read_bytes()).hexdigest() for name in FILES}


def inputs(raw,base,packet):
    model=b.inputs(raw,base,packet)
    fixed=json.loads((f.HERE/"selection.json").read_bytes())
    previous=json.loads((b.HERE/"selection.json").read_bytes())
    current=json.loads((prior.HERE/"selection.json").read_bytes())
    audit=json.loads((prior.HERE/"audit.json").read_bytes())
    check(audit["selection"]==sha256((prior.HERE/"selection.json").read_bytes()).hexdigest())
    check(current["proof"] and current["files"]==prior.identity())
    check(previous["files"]==prior.d.f.identity())
    middle=fixed["results"][str(LEVEL)]["methods"]
    old=fixed["results"]["0"]["methods"]["direct"]["winner"]
    entries={tag:row["winner"] for tag,row in middle.items()}
    entries.update(duo=old,adaptive=previous["selected"],discrete=current["best"])
    rules=dict(model["controls"],duo=[b.NOW]*16,adaptive=previous["selected"]["rule"],
               discrete=current["best"]["rule"])
    output={}
    for tag,rule in rules.items():
        chosen=entries[tag]
        extra=rule[0]!=b.NOW
        check(all(x==b.NOW for x in rule) or all(b.NOW<x<b.NO for x in rule))
        check(all(x<=y for x,y in zip(rule,rule[1:])))
        check(max(model["thresholds"])==2*b.K)
        output[tag]=dict(rule=rule,horizon=62 if extra else 63,width=571 if tag=="duo" else b.CAP,
                         resource=chosen["resource"],h=chosen["laws"][b.H]["active"],
                         o=chosen["laws"][b.O]["active"])
    return model,output


def bracket(evaluate,limit):
    cache={}
    def value(q):
        check(0<=q<=D)
        if q not in cache:
            cache[q]=evaluate(q)
        return cache[q]
    check(value(0)[1]<=limit<value(D)[0])
    def bound(side):
        lo,hi=0,D
        while lo+1<hi:
            mid=(lo+hi)//2
            if value(mid)[side]<=limit:
                lo=mid
            else:
                hi=mid
        return lo
    low=bound(1)
    high=bound(0)+1
    check(0<=low<high<=D)
    check(value(low)[1]<=limit<value(high)[0])
    return dict(level=limit,pass_at=low,fail_at=high,passed=value(low),failed=value(high),
                open_points=high-low-1,at_main=value(LEVEL),evaluations=len(cache))


def joint(a,b):
    low=min(a["pass_at"],b["pass_at"])
    high=min(a["fail_at"],b["fail_at"])
    return dict(pass_at=low,fail_at=high,unknown=high-low-1,
                margin_ppm=[str(Q((z-LEVEL)*10**6,D)) for z in (low,high)])


def trial(fn,model,rule,q):
    tab=model["thresholds"]
    gates=[b.FULL if h==b.NOW else f.worst(tab[h],q) for h in rule]
    solved,_=a.solve(fn,model["table"],model["scenario"],tab,gates,q)
    check(solved["delayed"]==0)
    return solved["interval"]


def run(raw,base,packet):
    start=t.start()
    files=identity()
    model,records=inputs(raw,base,packet)
    clock=dict(input=t.elapsed(start),risk={},duration={})
    life={}
    with a.compiled() as (fn,meta),f.a.compiled() as (future,cost):
        for tag,view in records.items():
            mark=t.start()
            risk=bracket(lambda q:trial(fn,model,view["rule"],q),b.LIMIT)
            check((risk["at_main"][1]<=b.LIMIT)==(tag!="duo"))
            view["risk"]=risk
            clock["risk"][tag]=t.elapsed(mark)
            for n in (63,view["horizon"]):
                width=view["width"]
                name=f"{width}_{n}"
                if name not in life:
                    begin=t.start()
                    def step(q):
                        return f.span(f.a.lifetime(future,model["scenario"],q,width,n))
                    life[name]=bracket(step,8*G)
                    clock["duration"][name]=t.elapsed(begin)
                view[str(n)]=dict(duration=name,combined=joint(risk,life[name]))
            print(tag,risk["pass_at"],risk["fail_at"],view["63"]["combined"],file=sys.stderr,flush=True)
    check(files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,grid=G,denominator=D,level=LEVEL,risk_binary=meta,
                duration_binary=cost,records=records,duration=life),clock


if __name__=="__main__":
    result,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
