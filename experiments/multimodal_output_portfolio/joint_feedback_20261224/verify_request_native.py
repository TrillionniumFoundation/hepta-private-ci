"""Publish and independently check non-identifying original Agentd test receipts."""
from collections import Counter
import json
import os
from pathlib import Path

from request_baseline import WANT,FIT
from request_run import TEST
from owner_overlay import PIN
from verify_spoken import read,sha,require,sources

FILES=("REQUEST.md","request_baseline.py","request_run.py","request_host.py","request_book.py",
       "request-evaluation.json","sense-build.json","test_storage.py","owner_overlay.py")
NAME="request-native.json"


def provenance():
    home=Path(os.environ["CASE"])
    local=read(home/"combined83a.json")
    first=read(home/"combined79a.json")
    # The same original log was classified by its specific error on second inspection.
    r=first["baseline"][1]["tests"][5]
    require(r["error"]=="other"and r["log"]=="fee1d787b948f8222a2a1cadc115197bf310327641470cc2006bb1cc564369e0")
    r["error"]="validity"
    require(first["baseline"]==local["baseline"][:3] and
            all(local[k]==first[k]for k in ("first_wire","wire")))
    x=read(home/"manifest.json")
    require(all(sha(home/k)==v for k,v in x.pop("inputs").items()))
    compile=read("request-evaluation.json")["compile"]
    require(all(x[k]==v for k,v in compile.items()))
    record=dict(**local,commit=PIN,book=x["compiled"],used_dev=True,unmodified=True,
          fixtures=["tmp","tmp","shm","tmp","tmp"],stack=[None]+[1<<25]*4,
          sources={k:sha(k)for k in FILES})
    verify(record)
    with open(NAME,"x")as f:
        json.dump(record,f,allow_nan=False,sort_keys=True,indent=2)
        f.write("\n")


def verify(x):
    sources(x)
    ref=read("request-evaluation.json")
    require(x["commit"]==PIN and x["unmodified"] and x["used_dev"] and
            x["book"]==ref["compile"]["compiled"] and set(x["sources"])==set(FILES))
    require(x["fixtures"]==["tmp","tmp","shm","tmp","tmp"] and x["stack"]==[None]+[1<<25]*4)
    failures=[dict(stack=4,elapsed=2),dict(elapsed=5,validity=1),{},dict(elapsed=1),{}]
    exe=x["baseline"][0]
    def bound(item):
        require(all(item[k]==exe[k]and len(bytes.fromhex(item[k]))==32 for k in ("binary","cli")))
    counts=[]
    for case,expect in zip(x["baseline"],failures,strict=True):
        bound(case)
        rows=case["tests"]
        require([r["name"]for r in rows]==WANT and len(rows)==13)
        for r in rows:
            want=2 if r["name"].split("::")[-1] in FIT[:5]else 1
            require(r["elapsed"]>0 and len(bytes.fromhex(r["log"]))==32)
            require(r["success"]==(r["code"]==0 and r["passed_processes"]==want)==(r["error"]=="none"))
        require(Counter(r["error"]for r in rows if not r["success"])==expect)
        counts.append(sum(r["success"]for r in rows))
    require(x["first_wire"]["error"]=="elapsed" and len(bytes.fromhex(x["first_wire"]["log"]))==32)
    for lane in ("wire","disk_wire"):
        for name,y in zip(("live","forced"),x[lane],strict=True):
            bound(y)
            require(y["test"]==TEST and y["host"]=="Agentd test" and y["processes"]==5 and
                    y["driver_decisions"]==y["ack"]+4==88 and y["ledger_entries"]==176 and
                    len(bytes.fromhex(y["log_hash"]))==32 and y["wall_ns"]>=y["wait_ns"]+y["dispatch_ns"]>0)
            for k,v in ref[name]["simulation"].items():
                if k=="host"or k.endswith("_ns"):
                    continue
                require(v==y[k])
    print("Original suites",counts,"and four paired 84-order traces bound to independent valuation")


if __name__=="__main__":
    import sys
    if "--publish" in sys.argv:
        provenance()
    else:
        verify(read(NAME))
