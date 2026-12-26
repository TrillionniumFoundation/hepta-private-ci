"""Reverse-order batches, then alternate the original and modified builds on an additional fixed panel."""
from pathlib import Path
import json
import os
import sys
from intent_load import STRICT,EXPECTED,attempt
from intent_compare import IMAGES
from intent_host import ROW,masks,SOURCE
from stack_load import controller
from sense_prepare import HERE,dump,check,digest,pin,put

PLAN="5b2f8a524df3b707766b40304c2ee58db7a3ab40c5ebf7e38a0c470eb38b9d8b"
PLATFORM="adbe8ed941cd1d924df95458c3e124c18c91d8cbb9db72c995ee08d2a37deb51"


def tasks(root):
    record=HERE/"intent_live.json"
    check(digest(record)==EXPECTED and digest(HERE/"PLATFORM_PLAN.md")==PLAN,"panel plan")
    fixed=json.loads(record.read_bytes())["result"]["validation"]["selected"]
    groups=[masks(root,d,"c") for d in range(2)]
    for i in range(12):
        items=[]
        signed=[]
        good=0
        for n in range(8*i,8*i+8):
            for d,k in enumerate(fixed):
                x=groups[d][n]
                raw=ROW.pack(d,1,k,1,n,x[0],x[k],x[3])
                items.append(raw)
                score=int(x[k]==x[3])
                signed.append(raw+(score<<32).to_bytes(8,"little"))
                good+=score
        yield b"".join(items),pin(b"".join(signed)),good


def scheduling():
    data=controller()
    check(all(data.get(k)==v for k,v in STRICT.items()) and len(os.sched_getaffinity(0))==1,"processor budget")
    return data


def run(old,new,source,platform,root,first,prior):
    initial=scheduling()
    image=digest(new)
    check(digest(old)==IMAGES["_fullopt"]!=image and digest(source)==SOURCE and digest(platform)==PLATFORM,"images")
    primary=json.loads(first.read_bytes())
    check(primary["binary"]==image and primary["strict"] and primary["fixture"]==SOURCE and
          primary["source"]==digest(HERE/"intent_load.py") and digest(first)==prior,"primary")
    cases=list(tasks(root))
    records=[]
    def validate(r,i):
        raw,receipt,good=cases[i]
        check(r["batch"]==i and r["n"]==16 and r["inputs"]==pin(raw) and
              r["passed"]==(r["code"]==0 and r["available_ns"]<=4000000000),"position")
        if r["code"]==0:
            check(r["receipt"]==receipt and r["correct"]==good,"verified result")
    check(len(primary["runs"])==6,"first coverage")
    for i,obs in enumerate(primary["runs"]):
        validate(obs,i)
    def try_batch(arm,i,program):
        obs=attempt(i,cases[i][0],program,root)
        validate(obs,i)
        records.append(dict(arm=arm,**obs))
    for i in reversed(range(6)):
        try_batch("reverse",i,new)
    for i in range(6,12):
        order=[("old",old),("new",new)]
        for arm,program in order[::-1] if i%2 else order:
            try_batch(arm,i,program)
    final=scheduling()
    check(digest(old)==IMAGES["_fullopt"] and digest(new)==image and digest(platform)==PLATFORM,"unchanged")
    totals={k:sum(q["passed"] for q in records if q["arm"]==k) for k in ("reverse","old","new")}
    totals["first"]=sum(q["passed"] for q in primary["runs"])
    return dict(plan=PLAN,source=digest(Path(__file__)),first=prior,old=digest(old),new=image,platform=PLATFORM,
                initial=initial,final=final,controlled=True,production=False,records=records,counts=totals,
                qualified=all(totals[k]==6 for k in ("first","reverse","new")))


if __name__=="__main__":
    result=run(*map(Path,sys.argv[1:7]),sys.argv[7])
    out=Path(sys.argv[8])
    put(out,(json.dumps(result,indent=2,sort_keys=True)+"\n").encode())
    print(json.dumps(dict(sha=digest(out),counts=result["counts"],bytes=out.stat().st_size)))
