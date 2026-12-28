"""Recount each seed and enforce the fixed no-tradeoff comparison."""
from pathlib import Path
from statistics import fmean,median
import json
import sys

from block_trial import EPOCHS,TEXT_LANGS
from massive_panel import body,digest,require


def aggregate(records,label):
    keys=["backoff","initial"]+[name+str(k) for name,steps in EPOCHS.items() for k in steps]
    result={}
    for key in keys:
        rows=[r for r in records if key in r["values"]]
        if not rows:
            continue
        item=[r["values"][key] for r in rows]
        train=[v["train"] for v in item]
        test=[v["test"][label] for v in item]
        t=dict(count=len(item),train=fmean(x["loss"] for x in train),
               loss=fmean(x["loss"] for x in test))
        for k in ("rows","hits","symbols","exact","starts"):
            t[k]=sum(x[k] for x in test)
        if key not in ("backoff","initial"):
            t["time_ns"]=median(r["ns"][key] for r in rows)
            t["all_three"]=sum(min(v["active"])>0 for v in item)
        result[key]=t
    ratios=[r["ns"]["edit8"]/r["ns"]["bp32"] for r in records
            if all(x in r["ns"] for x in ("edit8","bp32"))]
    ok=len(ratios)==len(records)
    verdict=dict(complete=ok,ratio=median(ratios) if ratios else None,passed=False)
    if ok:
        a,b=result["edit8"],result["bp32"]
        require(a["rows"]==b["rows"] and a["starts"]==b["starts"],"denominators")
        checks=dict(faster=median(ratios)<1,loss=a["loss"]<=b["loss"],
                    hits=a["hits"]>=b["hits"],exact=a["exact"]>=b["exact"])
        verdict.update(passed=all(checks.values()),checks=checks,
                       faster_seeds=sum(z<1 for z in ratios))
    return dict(results=result,primary=verdict)


def report(records,name):
    artificial=name in ("cp","random")
    labels=[name] if artificial else list(TEXT_LANGS)
    require([x["seed"] for x in records]==list(range(24 if artificial else 4)),"seeds")
    for r in records:
        require(len(r["init"])==len(r["lessons"])==64,"provenance")
        for arm,epochs in EPOCHS.items():
            finished=r["values"].get(arm+"_failure",{}).get("epoch",max(epochs)+1)
            ns=0
            for i in epochs:
                key=arm+str(i)
                require((key in r["values"])==(key in r["ns"])==(i<finished),"completion")
                if key not in r["values"]:
                    continue
                v=r["values"][key]
                require(r["ns"][key]>ns and set(v["test"])==set(labels),"time or menu")
                ns=r["ns"][key]
                for z in v["test"].values():
                    require(0<=z["hits"]<=z["rows"] and 0<=z["exact"]<=z["starts"] and
                            z["steps"]*z["exact"]<=z["symbols"]<=z["steps"]*z["starts"] and
                            z["loss"]>=0,"outcome")
    return dict(name=name,stream=digest([dict(init=x["init"],lessons=x["lessons"],
                                            values=x["values"]) for x in records]),
                summary={k:aggregate(records,k) for k in labels},records=records)


if __name__=="__main__":
    result=report([json.loads(x.read_bytes()) for x in sorted(Path(sys.argv[2]).glob("*.json"))],
                  sys.argv[1])
    sys.stdout.buffer.write(body(result)+b"\n")
