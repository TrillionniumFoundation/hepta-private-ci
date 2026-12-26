"""Lock the bounded sequential rule and its budgets from simulator laws, without real labels."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import life as l

s,t,d,check,S=l.s,l.t,l.d,l.check,l.S
HERE=Path(__file__).parent
N,M,EPS=s.N,s.M,s.a.EPS
FILES=("PLAN.md","__init__.py","life.py","test_life.py","choose.py","test_choose.py",
       "../student_teacher_likelihood/stress.py","../student_teacher_likelihood/dynamic.py",
       "../student_teacher_likelihood/selection.json","../student_teacher_likelihood/audit.json")
CONDITIONS=("independent","sizes")
BUDGETS=(2,4,8,16)
STEPS=2140
FOCUS=8


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def load(raw,packet):
    policy,k,laws=s.arrays(raw,packet)
    models={}
    for name,record in laws.items():
        row=record["digits"]
        trace=d.trace(policy,k,[row]*M)
        models[name]=dict(row=row,trace=trace)
    return models


def span(pair):
    return [t.lo(pair[0]),t.hi(pair[1])]


def lower_j(measures):
    h=measures["hidden"]["active"]
    i=measures["independent"]["sent"]
    return h[0]-i[1],h[1]-i[0]


def group(models,survival,n):
    periods=N//n
    measures={name:l.exposure(model["trace"],survival[name],n,periods,EPS)
              for name,model in models.items()}
    bound=max(measures[name]["declare"][1] for name in CONDITIONS)
    check(bound<=Q(1,20))
    return dict(laws={name:t.encode(values) for name,values in measures.items()},
                resource=span(lower_j(measures)),risk=t.hi(bound))


def span_table(model,c):
    law=model["row"]
    result,eb,ef=l.both(law,c,N-1)
    rows=l.survival(result,EPS)
    record=dict(tail=[span(pair) for pair in rows],backward_error=eb,forward_error=ef,
                missing=S-sum(law),sum63=span(l.total(rows,63)),sum31=span(l.total(rows,31)))
    return rows,record


def locate(values,length,target,limit):
    def valid(c):
        return max(values(c,length)[name][1] for name in CONDITIONS)<=target
    lo,hi=0,limit+1
    while hi-lo>1:
        mid=(hi+lo)//2
        if valid(mid):
            lo=mid
        else:
            hi=mid
    check((lo==0 or valid(lo)) and (hi>limit or not valid(hi)))
    return lo


def fixed(models,length,cap):
    return group(models,{key:l.exact(length-1,cap) for key in models},length)


def run(raw,packet):
    files=identity()
    start=t.start()
    models=load(raw,packet)
    prior=json.loads((s.HERE/"selection.json").read_bytes())
    check(prior["selected"]==128)
    details=prior["trials"]["128"]["mechanisms"]
    p=max(Q(details[name]["measures"]["declare"][1],t.GRID) for name in CONDITIONS)
    timing=dict(inputs=t.elapsed(start))
    cache={}
    def costs(c,n):
        if c not in cache:
            cache[c]={key:l.survival(l.backward(models[key]["row"],c,N-1),EPS) for key in CONDITIONS}
        return {name:l.total(values,n) for name,values in cache[c].items()}
    stamp=t.start()
    intervals={}
    unique=set()
    for repeats in (1,2):
        length=N//repeats
        scale=1+(repeats-1)*p
        budgets={}
        for B in BUDGETS:
            cap=Q(B)/scale
            c=locate(costs,length-1,cap,STEPS)
            if c>0:
                unique.add(c)
            budgets[B]=dict(threshold=c,per_segment=str(cap),hard=fixed(models,length,B//repeats))
            if c<STEPS:
                bad=costs(c+1,length-1)
                budgets[B]["next"]=dict(laws=t.encode(bad),violates=max(v[0] for v in bad.values())>cap)
            print(repeats,B,c,flush=True,file=sys.stderr)
        intervals[repeats]=dict(length=length,scale=str(scale),budgets=budgets,static=fixed(models,length,N))
    timing["search"]=t.elapsed(stamp)
    stamp=t.start()
    records={}
    for c in sorted(unique):
        survival={}
        report={}
        for name,model in models.items():
            survival[name],report[name]=span_table(model,c)
            if name in CONDITIONS:
                check(cache[c][name]==survival[name])
        records[c]=report
        for item in intervals.values():
            for B,row in item["budgets"].items():
                if row["threshold"]!=c:
                    continue
                length=item["length"]
                maximum=max(l.total(survival[kind],length-1)[1] for kind in CONDITIONS)
                row["conditional_upper"]=t.hi(maximum*Q(item["scale"]))
                check(row["conditional_upper"]<=B*t.GRID)
                row["watch"]=group(models,survival,length)
        print("checked",c,flush=True,file=sys.stderr)
    for interval in intervals.values():
        for B,row in interval["budgets"].items():
            if not row["threshold"]:
                row["watch"]=fixed(models,interval["length"],1)
                row["conditional_upper"]=t.hi(Q(interval["scale"]))
            check(row["conditional_upper"]<=B*t.GRID)
    timing["independent"]=t.elapsed(stamp)
    check(files==identity())
    timing["all"]=t.elapsed(start)
    return dict(files=files,scale=t.GRID,S=S,variation=str(EPS),p=str(p),primary=FOCUS,
                intervals=intervals,thresholds=records,searched=sorted(cache)),timing


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
