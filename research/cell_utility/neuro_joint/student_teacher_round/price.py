"""Recompute the two final schedules at frozen tariffs and serialize each setting."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

from . import recheck as c
from ..student_teacher_balance import price as old

HERE,g,t,check=c.HERE,old.g,old.t,c.check
FILES=("NATIVE.md","polish.json","rechecked.json","price.py","test_price.py",
       "../student_teacher_balance/fit.json","../student_teacher_balance/verified.json",
       "../student_teacher_balance/price.py","../student_teacher_balance/price.json",
       "../student_teacher_ratio/price.json","../student_teacher_pilot/price.json",
       "../student_teacher_slope/selection.json")
read=c.a.read
VERSIONS={1024:(10,1649),16384:(11,1650)}


def identity():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def choices(files):
    previous=read("../student_teacher_balance/fit")
    check(read("../student_teacher_balance/verified")["source"]==files["../student_teacher_balance/fit.json"])
    check(read("rechecked")["source"]==files["polish.json"])
    coarse=read("polish")
    fine=previous["results"]["16384"]
    return [(coarse["chosen"]["model"],bytes.fromhex(coarse["packet"])),
            (fine["model"],bytes.fromhex(fine["packet"]))]


def encode(step,n,k,delta,thresholds,payload):
    version,extra=VERSIONS[step]
    check(n in (*g.N,extra) and k in g.K and delta in g.DROP and len(payload)==142)
    return struct.pack("<BBHIqq",version,delta,n,k,*thresholds)+payload


def run():
    start=t.start()
    files=identity()
    initial=read("../student_teacher_ratio/price")["options"]
    alternative=read("../student_teacher_balance/price")["results"]
    policy=read("../student_teacher_slope/selection")
    costs=read("../student_teacher_pilot/price")
    results={}
    for model,payload in choices(files):
        step=model["step"]
        cfg,extra=VERSIONS[step]
        refs={}
        for width in (0,166,304):
            records={n:old.grid(model,n,policy,costs,width) for n in (*g.N,extra)}
            comparison=old.comparison(records,initial[str(width)]["records"])
            if step==16384:
                earlier=alternative[str(step)][str(width)]
                check(json.loads(json.dumps(records))==earlier["cases"])
                check(comparison==earlier["comparison"])
            other=old.comparison(records,alternative["1024"][str(width)]["cases"])
            digest=sha256()
            for n in (*g.N,extra):
                for k in g.K:
                    for delta in g.DROP:
                        row=records[n]["application"][k][delta]
                        header=encode(step,n,k,delta,row["cuts"],payload)
                        check(len(header)==166)
                        digest.update(header)
            refs[width]=dict(records=records,config=digest.hexdigest(),baseline=comparison,coarse_before=other,
                             positive=sum(records[n]["positive"] for n in g.N))
        results[step]=dict(id=cfg,n=extra,options=refs)
    check(files==identity())
    return dict(files=files,results=results,grid=g.R,shares=g.POP,columns=read("../student_teacher_balance/price")["columns"]),dict(
        total=t.elapsed(start))


if __name__=="__main__":
    result,clock=run()
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
