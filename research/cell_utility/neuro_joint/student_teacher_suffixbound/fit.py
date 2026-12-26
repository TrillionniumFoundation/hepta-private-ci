"""Find the first certified n for the all-state suffix constants on either side."""
from fractions import Fraction as Q
from math import ceil,log,log1p
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import suffix as s

v,HERE,t,check=s.old.v,s.HERE,s.t,s.check
FILES=("PLAN.md","__init__.py","suffix.py","test_suffix.py","fit.py","test_fit.py",
       "../student_teacher_bellman/pair.py","../student_teacher_bellman/envelope.cc",
       "../student_teacher_bellman/kernel.py","../student_teacher_round/polish.json",
       "../student_teacher_round/rechecked.json","../student_teacher_balance/verify.py",
       "../student_teacher_pilot/price.json")
GRID=tuple([0]+[2**j for j in range(8)])


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def contribution(base,gamma,n):
    return v.mul(v.pair(gamma),v.power(base,n))


def point(n,means,constants):
    left,right=means
    a,b=constants
    alpha=contribution(left,a,n)
    beta=contribution(right,b,n)
    c=ceil((n*log(left)+log(a)+log(1024))/log1p(1/1024))
    x=v.mul(alpha,v.power(s.BASE,-c))
    y=v.mul(beta,v.power(s.BASE,c-1))
    check(x[1]*1024<=v.S<x[0]*s.BASE*1024)
    check(20*y[1]<=v.S or 20*y[0]>v.S)
    return [c,v.ratio(x),v.ratio(y),20*y[1]<=v.S]


def first(means,constants):
    a,b=constants
    uv=means[0]*means[1]
    check(0<uv<1)
    n=ceil(log(s.BASE/(20480*a*b))/log(uv))
    target=v.pair(a*b*20480/s.BASE)
    check(v.mul(target,v.power(uv,n))[1]<=v.S<v.mul(target,v.power(uv,n-1))[0])
    record={}
    found=None
    for j in range(n-1,n+5):
        result=point(j,means,constants)
        record[j]=result
        if result[-1]:
            found=j
            break
    check(found is not None and 944<=found<=1649)
    return dict(necessary=n,first=found,rows=record,fees=s.old.money(found))


def run(raw,packet,steps):
    now=t.start()
    files=identity()
    model=s.seed()
    check(steps==sorted(set(steps)) and steps[0]==0 and all(k in GRID for k in steps))
    rows=s.a.original(raw,packet)
    entries=[s.initialize(rows,model,side) for side in (75,95)]
    means=[Q(x["info"]["cap"]) for x in entries]
    result={}
    clocks={}
    previous=0
    with s.p.compiled() as (fn,meta):
        for k in steps:
            stamp=t.start()
            for _ in range(k-previous):
                for item in entries:
                    s.advance(item,fn)
            previous=k
            data=[s.summarize(item) for item in entries]
            factors=[Q(x["consistent"],s.S) for x in data]
            report=first(means,factors)
            check(report["first"]>=k)
            if k==0:
                prior=s.read("../student_teacher_round/polish")["audit"]
                check(prior["first"]==report["first"])
                check(all(prior["rows"][str(j)]==row for j,row in report["rows"].items() if str(j) in prior["rows"]))
            result[k]=dict(bounds=data,decision=report)
            clocks[k]=t.elapsed(stamp)
            print(k,report["first"],[x["consistent"]/s.S for x in data],file=sys.stderr,flush=True)
    check(files==identity())
    return dict(files=files,compiler=meta,settings=[x["info"] for x in entries],scale=s.S,
                unit=v.R,source_unit=s.D,results=result),dict(times=clocks,total=t.elapsed(now))


if __name__=="__main__":
    answer,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),list(map(int,sys.argv[4:])))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,indent=2),file=out)
    print(json.dumps(answer,sort_keys=True,indent=2))
