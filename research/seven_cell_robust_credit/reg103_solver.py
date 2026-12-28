"""Paired solver-only diagnostic. Retain the REG100 objective and rerun the same first refusals."""
import reg101_core as baseline
from reg100_core import LEVEL
from pathlib import Path
import json,sys
from lineage_source import check,digest,wire


def run(folder):
    baseline.LEVEL=LEVEL
    fn=baseline.load(folder,[])
    output={}
    for part in ("known","fresh"):
        data=sum([json.loads(Path(f"reg100_{part}{i}.json").read_bytes()) for i in range(8)],[])
        prior=json.loads(Path(f"reg101_{part}.json").read_bytes())
        check(len(data)==len(prior)==128)
        results=[]
        for r,b in zip(data,prior,strict=True):
            h=baseline.decide(r,fn)
            check(b["seed"]==h["seed"]==r[0] and b["n"]==h["n"]==r[2][1][-1][0])
            check(b["was"]==h["was"])
            check(h["status"]!="passed" or (h["gap"]>=500000 and b["status"]=="passed"))
            if b["status"]=="dependency":
                check(h["status"]=="dependency")
            results.append([h["seed"],h["n"],h["status"],h.get("gap"),h.get("norm"),h["lower"],h.get("pin")])
        output[part]=dict(prior=digest(prior),rows=results)
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
