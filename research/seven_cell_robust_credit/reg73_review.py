"""Recheck the finite-risk table with all 208 population totals and ordered binary histories."""
from hashlib import sha256
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from lineage_arithmetic import sealed_load
from reg73_finite import run

HERE=Path(__file__).resolve().parent
N=207
Q=1<<32
BAD=2**64-1


def load(native):
    raw=(native/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()=="0b70ed80c859478ce13bcef56abff487506ab8def033f9437b885cb73c982404" and raw==(HERE/"reg73_native.json").read_bytes())
    record=json.loads(raw)["artifacts"]["finitehead"]
    check(sha256((HERE/record["source"]).read_bytes()).hexdigest()==record["source_sha256"])
    handles=[]
    fn=sealed_load(native/"finitehead.so",record,handles,{"finitehead":2})["finitehead"]
    return handles,fn


def risk(fn,m,k):
    score=F(0)
    past=F(0)
    for seq in product((0,1),repeat=m):
        p=F(1)
        left=[N-k,k]
        for t,y in enumerate(seq):
            p*=F(left[y],N-t)
            left[y]-=1
        if not p:
            continue
        pstar=F(left[1],sum(left))
        decision=F(fn(m,sum(seq)),Q)
        base=F(1+2*sum(seq),2*m+2)
        for y,n in enumerate(left):
            score+=p*F(n,N-m)*((decision-y)**2-(pstar-y)**2)
            past+=p*F(n,N-m)*((base-y)**2-(pstar-y)**2)
    return str(score),str(past)


def review(folder):
    handles,fn=load(folder)
    check(handles)
    ref=run()
    check(wire(ref)==(HERE/"reg73_finite.json").read_bytes())
    results=[]
    for row in ref["policy"]:
        m=row["m"]
        check(row["q"]==[fn(m,s) for s in range(m+1)])
        records=[risk(fn,m,k) for k in range(N+1)]
        check(digest(records)==row["rows"])
        results.append(digest(records))
    invalid=0
    for m,s in product([*range(32),Q,Q-1,BAD],repeat=2):
        if m in (2,3) and s<=m:
            continue
        invalid+=1
        check(fn(m,s)==BAD)
    return dict(states=2*(N+1),valid=7,invalid=invalid,profiles=results)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(review(Path(sys.argv[1]))))
