"""Solve the high resolution gates with local dual prices, keeping the original search intact."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import fit as d
from . import split as s

c,j,B,G,check,t,HERE=d.c,d.j,d.B,d.G,d.check,d.t,d.HERE
FILES=d.FILES+("first.json","first_runtime.json","sizes.json","refine.py","split.py","test_split.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def solve(fn,data,initial,branches):
    before=json.loads((HERE/"first.json").read_bytes())
    check(not before["proof"] and before["files"]==d.identity())
    m=15
    others=max(-((-v.hi)//c.UNIT) for k,v in branches.items() if k!=m)
    parts=dict(s.split(branches[m],others+1))
    ordered=sorted(parts,key=lambda h:parts[h].hi,reverse=True)
    check(ordered)
    info=[]
    seen={}
    best=initial["selected"]
    for key in ordered:
        branch=parts[key]
        hi=-((-branch.hi)//c.UNIT)
        record=dict(gate=key,upper=hi,price=branch.price,trials=[])
        info.append(record)
        print(key,hi,branch.price,flush=True,file=sys.stderr)
        target=max(others+1,d.f.key(best)[0])
        if hi<target:
            continue
        delta=100000
        while True:
            limit=max(target,hi-delta)
            proposed,_=d.filter_branch(data,branch,limit,fn,seen,record["trials"])
            measurements=record["trials"][-1]["summary"]
            print(key,limit,measurements.get("count"),measurements.get("held"),
                  measurements.get("streamed"),file=sys.stderr,flush=True)
            if proposed is None:
                break
            if proposed:
                if d.f.key(proposed)>d.f.key(best):
                    best=proposed
                    print("better",best["resource"],file=sys.stderr,flush=True)
                break
            if limit==target:
                break
            delta=delta*3//2
    bound=best["resource"][0]
    common=dict(checked_timeout=m,other_bound=others,search=info,target=bound)
    if bound<=others:
        return dict(best=best,proof=False,note="did not exceed other timeouts",tested=list(seen.values()),**common)
    final={}
    active=[]
    full=True
    for gate in ordered:
        branch=parts[gate]
        trace=[]
        row,paths=d.filter_branch(data,branch,bound,fn,seen,trace)
        final[gate]=trace[-1]["summary"]
        if row is None:
            full=False
        if row and d.f.key(row)>d.f.key(best):
            best=row
        active.extend(paths)
    included,rest=d.classify(seen,active,data,best)
    done=full and included==1 and all(x["result"]!="overlap" for x in rest)
    return dict(best=best,proof=done,remaining=active,alternatives=rest,tested=list(seen.values()),
                validation=final,**common)


def run(raw,base,packet):
    start=t.start()
    files=identity()
    model,original,branches=c.data(raw,base,packet)
    clock=dict(input=t.elapsed(start))
    with B.a.compiled() as (fn,meta):
        stamp=t.start()
        result=solve(fn,model,original,branches)
        clock["search"]=t.elapsed(stamp)
        stamp=t.start()
        stress={q:B.stress(fn,model,result["best"]["rule"],q) for q in B.f.a.DELTAS}
        clock["stress"]=t.elapsed(stamp)
    check(stress[B.Q0]["pass_both"] and files==identity())
    clock["total"]=t.elapsed(start)
    return dict(files=files,grid=G,compiler=meta,prior=original["selected"]["resource"],
                upper=original["upper"],sensitivity=stress,**result),clock


if __name__=="__main__":
    result,clock=run(*(Path(p).read_bytes() for p in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as fp:
        print(json.dumps(clock,sort_keys=True,indent=2),file=fp)
    print(json.dumps(result,sort_keys=True,indent=2))
