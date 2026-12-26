"""Complement the fixed-table lower recursion with an independent upper envelope."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
import time

from . import upper as a

HERE,check=a.HERE,a.check
FILES=("PLAN.md","upper.cc","upper.py","test_upper.py","verify.py","test_verify.py",
       "../student_teacher_overlap/scan.json","../student_teacher_overlap/verified.json",
       "../student_teacher_separate/audit.py","../student_teacher_separate/fit.json")


def tick():
    return time.process_time_ns(),time.monotonic_ns()


def elapsed(start):
    x,y=tick()
    return dict(cpu=x-start[0],wall=y-start[1])


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def agrees(first,second):
    return all(max(x[0],y[0])<=min(x[1],y[1]) for x,y in zip(first,second,strict=True))


def bounds(entries,n):
    (x,i,_),(y,j,_)=[a.window(n,values[-1],info) for values,info in entries]
    return [-i,1+j],[-x,1+y]


def certify(record,laws,apply):
    stamp=tick()
    d=record["size"]
    labels=read("../student_teacher_overlap/scan")["grids"][str(d)]["single_pair"]["score"]
    check(labels==record["labels"] and len(labels)==64)
    entries=[a.build(laws,labels,side,d) for side in (75,95)]
    digest=sha256()
    uncertain=[]
    first=None
    tested={}
    check(record["first"]==read("../student_teacher_overlap/verified")["necessary"]==944)
    for n in range(1,record["verified_until"]+1):
        for values,_ in entries:
            apply(*values)
        if n<944:
            continue
        possible,certain=bounds(entries,n)
        digest.update(struct.pack("<5i",n,*possible,*certain))
        if certain[0]<=certain[1]:
            if first is None:
                first=n
        elif possible[0]<=possible[1]:
            uncertain.append(n)
        previous=record["rows"].get(str(n))
        if previous is None:
            continue
        row=dict(possible=possible,certified=certain)
        for key in ("single_pair","threshold"):
            if key not in previous:
                continue
            ref=previous if key=="threshold" else previous["single_pair"]
            c=ref["threshold"]
            for tag,k in (("errors",c),("adjacent",c-1)):
                if tag not in ref:
                    continue
                values=[a.risk(n,r,z) for r,z in zip(entries,(-k,k-1),strict=True)]
                check(agrees(values,ref[tag]))
                row[key+"_"+tag]=values
        tested[n]=row
    if first is not None and record["earliest"] is not None:
        check(first==record["earliest"] or first in record["uncertain"] or record["earliest"] in uncertain)
    return dict(size=d,earliest=first,uncertain=uncertain,digest=digest.hexdigest(),
                span=[944,n],settings=[info for values,info in entries],rows=tested),elapsed(stamp)


def run(raw,packet,names):
    stamp=tick()
    ref=identity()
    laws=a.source(raw,packet)
    results={}
    times={}
    source={}
    with a.compiled() as (apply,meta):
        for name in names:
            path=HERE/(name+".json")
            source[name]=sha256(path.read_bytes()).hexdigest()
            table=read(name)
            check(all(sha256((HERE/k).read_bytes()).hexdigest()==h for k,h in table["files"].items()))
            check(table["unit"]==a.R)
            for key,record in table["results"].items():
                check(key not in results and int(key)==record["size"])
                results[key],times[key]=certify(record,laws,apply)
                print(key,results[key]["earliest"],results[key]["uncertain"],file=sys.stderr,flush=True)
    check(results and ref==identity())
    return dict(files=ref,source=source,results=results,compiler=meta,unit=a.R,scale=a.U),dict(
        total=elapsed(stamp),times=times)


if __name__=="__main__":
    report,clock=run(Path(sys.argv[2]).read_bytes(),Path(sys.argv[3]).read_bytes(),sys.argv[4:])
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,sort_keys=True,indent=2))
