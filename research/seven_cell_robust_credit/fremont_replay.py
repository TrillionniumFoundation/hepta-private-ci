"""Verify independently at a single site. Do not need to share original traffic or the other site's CSV files."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from deferred_check import wire
from fremont_evidence import verify
from fremont_partial import failed
from fremont_reference import recorded
from fremont_series import completed,interrupted,report
from scale_audit import check
from settle_split_check import digest


def replay(source,base,role,items):
    check(role in ("AC","B"))
    scope = [item["year"] for item in items if item["attempt"]==1]
    check({p.name for p in source.glob("*.csv")}=={f"{y}{p}.csv" for y in scope for p in role})
    log = []
    for item in items:
        year,n = item["year"],item["attempt"]
        trials = base/f"frTrial{n}"
        expect = recorded("fremont_"+role.lower()+"_"+item["file"]+".json")
        if item["status"]=="complete":
            wanted = expect[str(year)]
            actual = verify(source,year,trials/f"fremont{year}",role)
        else:
            wanted = expect
            actual = failed(source,trials,role,year)
        check(wire(wanted)==wire(actual))
        log.append([year,n,digest(wire(actual))])
    return dict(role=role,attempts=len(log),years=len(scope),fingerprint=digest(wire(log)))


def controls(items):
    refused = []
    def reject(name,fn):
        try:
            fn()
        except ValueError:
            refused.append(name)
            return
        raise AssertionError(name)
    first = next(v for v in items if v["status"]=="complete")
    bad = next(v for v in items if v["status"]=="interrupted")
    def records(v):
        a,b = [recorded("fremont_"+s+"_"+v["file"]+".json") for s in ("ac","b")]
        return (a,b) if v["status"]=="interrupted" else (a[str(v["year"])],b[str(v["year"])])
    a,b = records(first)
    u,v = records(bad)
    reject("drop first",lambda:report(items[1:]))
    reject("double booking",lambda:report([*items,first]))
    reject("ignore paid failure",lambda:report([i for i in items if i is not bad]))
    reject("lost last",lambda:report(items[:-1]))
    reject("wrong channel",lambda:completed(first,a,dict(b,channel="0"*64)))
    reject("swapped roles",lambda:completed(first,b,a))
    reject("reordered observations",lambda:completed(first,a,dict(b,stamps=b["stamps"][::-1])))
    reject("no elapsed",lambda:completed(first,dict(a,elapsed_ns=[]),b))
    reject("no relay time",lambda:completed(first,dict(a,exchange_ns=[]),b))
    reject("service exceeds exchange",lambda:completed(first,a,dict(b,service_ns=a["exchange_ns"])))
    for p,side in (("A",a),("B",b),("C",a)):
        t = deepcopy(side)
        t["counts"][p][2] += 1
        reject("extra read "+p,lambda:completed(first,a if side==b else t,t if side==b else b))
    flip = deepcopy(a["cases"])
    flip[0][2] ^= 1
    reject("flip both decisions",lambda:completed(first,dict(a,cases=flip),dict(b,cases=flip)))
    reject("claim exit success",lambda:interrupted(bad,dict(u,failure=dict(u["failure"],code=0)),v))
    reject("false remote confirmation",lambda:interrupted(dict(bad,ack_pairs=10),u,v))
    reject("absent B physical count",lambda:interrupted(bad,u,dict(v,counts={})))
    reject("no physical pin",lambda:interrupted(bad,u,dict(v,rows={})))
    return dict(count=len(refused),refused=refused)


if __name__=="__main__":
    items = recorded("fremont_relay.json")
    check(wire(report(items))==wire(recorded("fremont_series.json")))
    if len(sys.argv)==1:
        result = controls(items)
    else:
        role,source,base = sys.argv[1:]
        result = replay(Path(source),Path(base),role,items)
    print(json.dumps(result,sort_keys=True,indent=2))
