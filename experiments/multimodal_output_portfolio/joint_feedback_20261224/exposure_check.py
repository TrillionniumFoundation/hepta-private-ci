"""Load only the two checked additive functions. Independently replay integer box debits."""
from pathlib import Path
from ctypes import CDLL, c_uint32, c_uint64
from hashlib import sha256
from random import Random
import json
import os
import time

from exposure import CAP, REFUSE, TOP, workload, exposure
from exposure_parts import workload as cases


def check(ok):
    if not ok:
        raise ValueError("exposure replay")


def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()


def ready(name, path):
    r = json.loads(Path(name+"-build.json").read_bytes())
    check(r["source"] == sha(name+".hia") and r["shared"] == sha(path) and
          r["bytes"] == path.stat().st_size and r["core_admitted"] and not r["adopted"] and
          [q["status"] for q in r["checks"]] == ["proved"]*3 and
          [q["claim"] for q in r["checks"]] == ["core_admission","encoding_check","lowering_refinement"])
    lib = CDLL(str(path.resolve()))
    fn = getattr(lib,name)
    fn.restype = c_uint32 if name=="squares" else c_uint64
    fn.argtypes = [fn.restype]*(2 if name=="squares" else 3)
    return fn


def table(sq):
    t = [0]
    for i in range(65535):
        v = sq(i,t[-1])
        check(v == (i+1)**2)
        t.append(v)
    return t


def calculate(debit,t,cash,span,x,y):
    if span not in (255,65535) or min(x,y)<0 or max(x,y)>span or not 0 <= cash <= CAP:
        return REFUSE
    if y < x:
        x, y = span-x, span-y
    return debit(cash,t[x],t[y])


def run(root):
    start=time.monotonic()
    fn={k:ready(k,root/(k+".so")) for k in ("holdback","squares")}
    small=0
    for k,v in fn.items():
        for case in cases(k)["cases"]:
            check(v(*case["arguments"]) == case["expected"]["values"][0])
            small += 1
    tab=table(fn["squares"])
    debit=fn["holdback"]
    for r in workload()["cases"]:
        check(calculate(debit,tab,*r["arguments"]) == r["expected"]["values"][0])
    rng=Random(2026122503)
    good=bad=0
    for i in range(2**17):
        s=255 if i<65536 else 65535
        x,y=divmod(i,256) if i<65536 else (i-65536,rng.randrange(65536))
        charge = CAP-exposure(CAP,s,x,y)
        for cash in (max(0,charge-1),charge,CAP):
            ans=calculate(debit,tab,cash,s,x,y)
            check(ans==exposure(cash,s,x,y))
            if ans == REFUSE:
                bad+=1
            else:
                good+=1
    for _ in range(4096):
        args=rng.randrange(TOP+1),rng.randrange(TOP+1),rng.randrange(TOP+1)
        check(debit(*args)==REFUSE)
    files=("exposure.py","exposure.hia","exposure_parts.py","exposure_check.py","holdback.hia",
           "squares.hia","squares-build.json","holdback-build.json","exposure-build.json")
    out=dict(sources={k:sha(k) for k in files},valid=good,insufficient=bad,overflow=4096,
             built=small,original=len(workload()["cases"]),entries=len(tab),seconds=time.monotonic()-start)
    with Path("exposure-check.json").open("x") as f:
        print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False),file=f)
    print(small,good,bad,out["seconds"])


if __name__ == "__main__":
    run(Path(os.environ["HIA_KIT"]))
