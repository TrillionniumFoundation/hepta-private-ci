"""Validate the stage profiles separately from the ordinary startup comparison."""
from fractions import Fraction as F
import json,sys
from pathlib import Path
from lineage_source import check,digest,wire
from reg86_review import interpret
from reg87_inject import LABELS
from reg76_launch import ORDER

ROOT=Path(__file__).resolve().parent


def read(k):
    return json.loads((ROOT/("reg87_"+k+".json")).read_bytes())


def summary(data,order):
    verified=interpret(data,read("build"),order)
    n=verified["n"]
    result=[]
    for mode in (0,1):
        subset=[x["reading"] for x in data if x["mode"]==mode]
        sums={k:0 for k in LABELS}
        diffs=[]
        for record in subset:
            opened=sum(x[3]+x[6] for x in record["stats"])
            stages=record["stages"]
            check(len(stages)==22 and all(s>=0 for s in stages))
            check(sum(stages)<=opened)
            diffs.append(opened-sum(stages))
            for name,x in zip(LABELS,stages,strict=True):
                sums[name]+=x
        check(len(subset)==n)
        total=sum(diffs)+sum(sums.values())
        check(total==verified["paired"]["memory_ns"]["after" if mode else "before"])
        result.append(dict(totals=sums,remainder=sum(diffs),open_ns=total,
                           per_batch={k:str(F(v,n)) for k,v in sums.items()}))
    return dict(input=digest(data),pairs=n,profile=result,paired=verified["paired"],
                pass_time=verified["pass_time"],within_cpu=verified["within_cpu"])


if __name__=="__main__":
    sys.stdout.buffer.write(wire(dict(pilot=summary(read("pilot"),ORDER[:2]),
                                      full=summary(read("full"),ORDER))))
