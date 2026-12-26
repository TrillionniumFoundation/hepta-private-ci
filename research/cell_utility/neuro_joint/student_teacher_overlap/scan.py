"""Necessary size for arbitrary tests and an achievable size for a single fixed pair."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import law as l

HERE,t,check=l.HERE,l.t,l.check
FILES=("PLAN.md","__init__.py","step.cc","law.py","test_law.py","scan.py","test_scan.py",
       "../student_teacher_ratio/fit.py","../student_teacher_ratio/fit.json",
       "../student_teacher_ratio/power.py","../student_teacher_ratio/power.json",
       "../student_teacher_separate/audit.py","../student_teacher_separate/fit.json",
       "../student_teacher_round/rechecked.json")


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def trial(counts,step,split,apply):
    since=t.start()
    laws,labels=l.kernels(counts,step,split)
    radius=56*step
    width=radius*2+1
    pair=[l.np.zeros(width,dtype=l.np.uint64) for _ in range(2)]
    for x in pair:
        x[radius]=l.S
    keep={}
    digest=sha256()
    prev=None
    done=False
    for n in range(1,l.CAP+1):
        for state,kernel in zip(pair,laws,strict=True):
            apply(kernel,state)
        if n<455:
            continue
        row=l.evidence(pair,step,n,split)
        digest.update(json.dumps(row,sort_keys=True,separators=(",",":")).encode("ascii"))
        if n in (455,456,512,768,1024):
            keep[n]=row
        if row["success"]!=split:
            check(prev is not None and prev["success"]==split)
            done=True
            keep[n-1]=prev
            keep[n]=row
            break
        prev=row
    check(done)
    result=dict(width=width,terms=[len(x[0]) for x in laws],cut=n,split=split,digest=digest.hexdigest(),
                range=[455,n],score=labels,rows=keep,
                recurrence_bytes=(8*len(pair)+16)*width+12*sum(len(x[0]) for x in laws))
    return result,t.elapsed(since)


def run(raw,packet):
    now=t.start()
    files=identity()
    counts,rho=l.source(raw,packet)
    check(l.p.a.read("../student_teacher_ratio/power")["general"]["affinity"]==rho)
    control=l.p.a.read("../student_teacher_round/rechecked")["verified"]
    check(control["first"]==control["necessary"]==l.CAP)
    outcomes,times={},{}
    with l.compiled() as (apply,meta):
        for step in l.BASES:
            record,clock={},{}
            for key,split in (("necessary",True),("single_pair",False)):
                record[key],clock[key]=trial(counts,step,split,apply)
                print(step,key,record[key]["cut"],file=sys.stderr,flush=True)
            outcomes[step]=record
            times[step]=clock
    lower=max(row["necessary"]["cut"] for row in outcomes.values())
    upper=min(row["single_pair"]["cut"] for row in outcomes.values())
    check(456<=lower<=upper<=l.CAP and files==identity())
    return dict(files=files,scale=l.S,unit=l.R,variation=str(l.E),compiler=meta,grids=outcomes,
                necessary=lower,single_pair=upper),dict(total=t.elapsed(now),times=times)


if __name__=="__main__":
    report,clock=run(*(Path(x).read_bytes() for x in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
