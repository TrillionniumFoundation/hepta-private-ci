"""Recompute all primary, reverse, follow-up and reference timing outcomes from immutable receipts."""
from collections import defaultdict
import json
from pathlib import Path
import sys
from intent_compare import IMAGES,distribution
from intent_platform import PLAN,PLATFORM,tasks
from intent_load import STRICT,SOURCE,EXPECTED
from sense_prepare import HERE,digest,pin,check

IMAGE="0a42deb6eca4b9776c50a61a38b3b54b6d58d3bcf6260795a7f5fb0060284a95"


def check_scope(report,strict):
    for name in ("initial","final"):
        cap=report[name]
        check(all(cap[k]==v for k,v in STRICT.items())==strict,"limits")
    if strict:
        d=report["final"]
        check(int(d["memory.peak"])<=int(STRICT["memory.max"]) and d["memory.swap.peak"]=="0" and
              int(d["pids.peak"])<=256,"peaks")


def compare(root):
    check(digest(HERE/"../../codex-rs/login/src/auth/default_client.rs")==PLATFORM,"tested change")
    check(digest(HERE/"../../codex-rs/hepta-agentd/tests/mixed_policy.rs")==SOURCE,"fixture")
    cases=list(tasks(root))
    check(len(cases)==12 and len({pin(r[0]) for r in cases})==12,"batches")
    markers=defaultdict(list)
    refs={}
    def collect(r,i,tag):
        raw,ans,hits=cases[i]
        check(r["batch"]==i and r["n"]==16 and r["inputs"]==pin(raw),"task sequence")
        if r["code"]==0:
            check(r["receipt"]==ans and r["correct"]==hits,"verified answers")
        else:
            check(r["receipt"] is None and r["correct"] is None,"failed case")
        check(r["passed"]==(r["code"]==0 and r["available_ns"]<=4000000000),"deadline")
        markers[tag].append(r)
    for label,k,mode in (("first","pin","strict"),("default","default","strict"),
                         ("standard_pin","pin","standard"),("standard_default","default","standard")):
        path=HERE/f"platform_{mode}_{k}.json"
        report=json.loads(path.read_bytes())
        check_scope(report,mode=="strict")
        check(report["binary"]==IMAGE and report["fixture"]==SOURCE and report["record"]==EXPECTED and
              report["source"]==digest(HERE/"intent_load.py") and report["strict"]==(mode=="strict") and
              len(report["runs"])==6,"original protocol")
        for i,r in enumerate(report["runs"]):
            collect(r,i,label)
        refs[label]=digest(path)
    add=HERE/"platform_confirm.json"
    data=json.loads(add.read_bytes())
    check(data["plan"]==PLAN and data["first"]==refs["first"] and data["new"]==IMAGE and
          data["source"]==digest(HERE/"intent_platform.py") and data["old"]==IMAGES["_fullopt"] and
          data["platform"]==PLATFORM,"comparison")
    check_scope(data,True)
    refs["comparison"]=digest(add)
    order=[("reverse",i) for i in reversed(range(6))]
    for i in range(6,12):
        order.extend([(k,i) for k in (("new","old") if i%2 else ("old","new"))])
    for (tag,i),observed in zip(order,data["records"],strict=True):
        check(tag==observed["arm"],"alternation")
        collect(observed,i,tag)
    olddata=HERE/"intent_strict_affinity.json"
    refs["previous"]=digest(olddata)
    old=json.loads(olddata.read_bytes())
    check_scope(old,True)
    check(old["binary"]==data["old"],"same reference")
    for i,r in enumerate(old["runs"]):
        collect(r,i,"previous")
    summary={}
    for k,rows in markers.items():
        check(len(rows)==6,"full set")
        value=dict(correct=sum(v["correct"] or 0 for v in rows),valid=sum(v["code"]==0 for v in rows),
                   timely=sum(v["passed"] for v in rows),wall_ns=distribution([v["available_ns"] for v in rows]),
                   cpu_ns=distribution([v["children_cpu_ns"] for v in rows]))
        if k in ("new","first"):
            previous=markers["old" if k=="new" else "previous"]
            value["ratios"]=distribution([round(x["available_ns"]/y["available_ns"],6)
                                           for x,y in zip(previous,rows,strict=True)])
        summary[k]=value
    n=sum(summary[k]["timely"] for k in ("first","reverse","new"))
    check(data["qualified"]==(n==18) and all(summary[k]["timely"]==v for k,v in data["counts"].items()),"held outcomes")
    return dict(code=digest(Path(__file__)),reports=refs,summary=summary,strict_primary=n,
                tested_queries=192,controlled_only=True,original_service_qualified=False)


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True))
