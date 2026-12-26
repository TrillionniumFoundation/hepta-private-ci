"""Bracket the largest contamination compatible with each robust condition. Supply witnesses."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

from . import kernel as k

f,t,S,HERE,D,check=k.f,k.f.t,k.S,k.HERE,k.D,k.check
FILES=("PLAN.md","__init__.py","worst.cc","kernel.py","test_kernel.py","solve.py","test_solve.py",
       "../student_teacher_duo/fit.py","../student_teacher_duo/selection.json",
       "../student_teacher_duo/robust.json","../student_teacher_admit/selection.json")
EXAMPLES=(0,10**4,10**5,10**7)


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def scenarios(raw,base,body):
    prior,weights,radius,steps,policy=f.inputs(raw,base)
    selection=json.loads((f.HERE/"selection.json").read_bytes())
    check(selection["files"]==f.identity() and t.metadata(body)==selection["packet"])
    check(prior["grid"]==t.GRID and f.WIDTH==k.L and radius==k.K)
    check(policy==body[2*t.a.N:] and policy[k.K]==1)
    revised=list(struct.unpack_from("<"+"h"*t.a.N,body))
    check(all(x==y or y==2*k.K for x,y in zip(steps,revised,strict=True)))
    result={}
    for name,jumps in (("old",steps),("selected",revised)):
        key=jumps.index(2*k.K)
        check(f.s.event(policy,k.K,jumps[key])==(1,1))
        laws=f.movement(weights,k.K,jumps)
        rows=[laws[condition]["row"] for condition in f.c.CONDITIONS]
        error=max(S-sum(row) for row in rows)
        result[name]=dict(rows=list(map(k.pack,rows)),error=error,trigger=key)
    return result,policy


def interval(floor,loss,duration):
    n=k.N-1 if duration else k.M
    rounding=2*n+(n*(n-1)//2 if duration else n)*loss
    cap=n if duration else 1
    variation=n*cap*f.EPS
    return max(Q(0),Q(floor,S)-variation),min(Q(cap),Q(floor+rounding,S)+variation)


def search(evaluate,limit):
    # Both tests are monotone because contamination always sets the best continuation.
    check(evaluate(0)[1]<=limit<evaluate(D)[0])
    def endpoint(side):
        lo,hi=0,D
        while hi-lo>1:
            mid=(lo+hi)//2
            if evaluate(mid)[side]<=limit:
                lo=mid
            else:
                hi=mid
        return lo
    valid=endpoint(1)
    fail=endpoint(0)+1
    check(valid<fail)
    return valid,fail


def pack(bits):
    size=(len(bits)+7)//8
    raw=bytearray(size)
    for i,b in enumerate(bits):
        raw[i//8]|=b<<(i%8)
    return zlib.compress(raw,9).hex()


def threshold(kernel,policy,scenario,duration,prior):
    limit=8 if duration else Q(1,20)
    costs={}
    def evaluate(q):
        if q not in costs:
            value,witness=k.run(kernel,policy,scenario["rows"],duration,q)
            costs[q]=(interval(value,scenario["error"],duration),value,witness)
        return costs[q][0]
    clean=evaluate(0)
    check(t.lo(clean[0])<=prior[1] and t.hi(clean[1])>=prior[0])
    first,failed=search(evaluate,limit)
    examples={str(q):f.c.span(evaluate(q)) for q in EXAMPLES}
    check(evaluate(first)[1]<=limit<evaluate(failed)[0])
    # If no report is contaminated, the chosen history-dependent rule is in the old class.
    # A switch could change at most all decisions that follow that report.
    effect=(k.N-1)*(k.N-2)//2 if duration else k.M
    simple=int(max(0,(limit-clean[1])*D/effect))
    check(simple<=first)
    edges={}
    for tag,q in (("pass",first),("violation",failed)):
        span,value,witness=costs[q]
        edges[tag]=dict(q=q,bounds=f.c.span(span),floor=value,packed=pack(witness),
                        length=len(witness),ones=sum(witness),digest=sha256(witness).hexdigest())
    return dict(calls=len(costs),limit=str(limit),simple=simple,bracket=edges,
                unresolved=failed-first-1,examples=examples)


def run(raw,base,body):
    start=t.start()
    files=identity()
    models,policy=scenarios(raw,base,body)
    original=json.loads((f.HERE/"robust.json").read_bytes())
    results={}
    clock=dict(input=t.elapsed(start))
    with k.compiled() as (kernel,version):
        for name,info in models.items():
            reports={}
            for mode in ("risk","duration"):
                mark=t.start()
                row=threshold(kernel,policy,info,mode=="duration",original[name][mode])
                clock[name+"_"+mode]=t.elapsed(mark)
                reports[mode]=row
                print(name,mode,[item["q"] for item in row["bracket"].values()],file=sys.stderr,flush=True)
            combined={tag:min(v["bracket"][tag]["q"] for v in reports.values())
                      for tag in ("pass","violation")}
            results[name]=dict(trigger=info["trigger"],loss=info["error"],models=reports,combined=combined)
    clock["all"]=t.elapsed(start)
    check(files==identity())
    return dict(files=files,compiler=version,scale=t.GRID,denominator=D,results=results),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
