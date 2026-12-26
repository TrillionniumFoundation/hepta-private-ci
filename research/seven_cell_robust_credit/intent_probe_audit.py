"""Aggregate nested monotone time intervals and recheck every marked receipt."""
from pathlib import Path
from statistics import median
import json
import sys
from intent_compare import sample
from intent_segments import MARKED
from intent_load import STRICT
from sense_prepare import HERE,digest,check


def compare(root):
    summaries={}
    for kind in ("marks","driver"):
        for mode in ("strict","standard"):
            name=f"intent_{mode}_{kind}"
            path=HERE/(name+".json")
            meta=json.loads(path.read_bytes())
            check(meta["fixture"]==MARKED and meta["mode"]==mode and not meta["qualification"] and
                  meta["source"]==digest(HERE/"intent_segments.py"),"diagnostic")
            if mode=="strict":
                check(all(meta[s][k]==v for k,v in STRICT.items() for s in ("initial","final")),"quota")
            if kind=="driver":
                check(meta["probes"]==digest(HERE/"intent_driver_marks.py") and meta["reader"]==digest(HERE/"intent_driver.py"),
                      "inner sequence")
            cases=meta["samples"]
            for r,expected in zip(cases,sample(root),strict=True):
                check(all(r[k]==v for k,v in expected.items()),"fixed answers")
                check(r["wall_ns"]==sum(r["segments_ns"].values())+r["other_ns"],"external envelope")
                if kind=="driver":
                    q=r["driver"]
                    for key in ("first","tasks"):
                        for unit,external in (("ns","segments_ns"),("us","scope_us")):
                            check(sum(q[key+"_"+unit].values())<=r[external]["execute_"+key],"inner envelope")
                    for (t,u),(a,b) in zip(q["details"],r["per_task_ns_us"],strict=True):
                        check(0<=t<=a and 0<=u<=b,"stage envelope")
            if kind=="marks":
                ticks=[r["scope_us"] for r in cases]
                walls=[r["segments_ns"] for r in cases]
            else:
                ticks=[r["driver"]["tasks_us"] for r in cases]
                walls=[r["driver"]["tasks_ns"] for r in cases]
            total=sum(sum(x.values()) for x in ticks)
            items={k:dict(cpu_us=median(x[k] for x in ticks),wall_ns=median(x[k] for x in walls),
                          fraction=round(sum(x[k] for x in ticks)/total,7)) for k in ticks[0]}
            summaries[name]=dict(source=digest(path),n=len(cases),cpu_us=total,stages=items)
    return dict(code=digest(Path(__file__)),diagnostic=True,results=summaries)


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True))
