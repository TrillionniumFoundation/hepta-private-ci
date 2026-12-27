"""Validate two role reports, relay channels and complete AC learning on independent meters."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from deferred_check import HERE,wire
from fremont_reference import YEARS,recorded
from fremont_timing_report import report
from scale_audit import check
from selector_report import use
from settle_split_check import digest
from settle_timing_report import LIMITS

PEER = "f64999fee58830c40e7cad8b50edabc0c5a67702e50331b07e993519fc1d47a9"


def panel(year,ac,b,relay):
    check(year==relay["year"] and relay["complete"] and "failure" not in relay)
    check(ac["result"]["channel"]==b["result"]["channel"]==relay["channel"])
    check(len(relay["wait_ns"])==16)
    for role,entry in (("AC",ac),("B",b)):
        meter = entry["meter"]
        check(entry["result"]["role"]==meter["role"]==role and meter["success"])
        check(meter["year"]==year and meter["limits"]==LIMITS and meter["source"]==PEER)
        after = meter["after"]
        check(meter["cpu"]==[1] and use(meter)>0 and 0<meter["elapsed"]<relay["runtime_ns"])
        check(after["memory.swap.peak"]==0 and 0<after["memory.peak"]<=2**31 and 0<after["pids.peak"]<=256)
    between = relay["wait_ns"]
    exchange,service = ac["result"]["exchange_ns"],b["result"]["service_ns"]
    check(all(type(w)==int and e>=w>=s>0 for e,w,s in zip(exchange,between,service,strict=True)))
    check(0<relay["ready"]<relay["runtime_ns"]-sum(between))
    check(sum(service)<b["meter"]["elapsed"])
    timing = {k:ac["meter"][k] for k in ("limits","cpu","prior","after")}
    return dict(year=year,build="selector",variant="grouped",wall_ns=ac["meter"]["elapsed"],
                actor=ac["result"],judge=b["result"],wire_ns=ac["wire_ns"],**timing)


def negative(a,b,r):
    y = YEARS.start
    panel(y,a,b,r)
    cases = [(2,("complete",),False),(2,("year",),y+1),(2,("channel",),"0"*64),
             (2,("wait_ns",0),0),(2,("wait_ns",1),a["result"]["exchange_ns"][1]+1),
             (1,("meter","success"),False),(0,("meter","after","pids.peak"),257),
             (0,("meter","limits","cpu.max"),"max 100000"),(1,("meter","after","memory.swap.peak"),1),
             (1,("meter","source"),"a"*64),(1,("result","role"),"AC"),(0,("meter","cpu"),[0,1])]
    for index,keys,wrong in cases:
        v = deepcopy([a,b,r])
        target = v[index]
        for k in keys[:-1]:
            target = target[k]
        target[keys[-1]] = wrong
        try:
            panel(y,*v)
        except ValueError:
            continue
        raise ValueError("accepted altered panel")
    return len(cases)


def audit(raw=None):
    check(digest((HERE/"peer_fremont.py").read_bytes())==PEER)
    roles = {role:recorded(f"peer_{role}_early.json")+recorded(f"peer_{role}_late.json")
             for role in ("ac","b")}
    relay = recorded("peer_relay.json")
    years = [panel(y,a,b,r) for y,a,b,r in zip(YEARS,roles["ac"],roles["b"],relay,strict=True)]
    out = report(years,raw,build="selector")
    check(out["operational_same_host"] and out["slots"]==96)
    del out["operational_same_host"]
    out["two_host_complete"] = True
    previous = recorded("selector_fremont_result.json")["totals"]["selector"]
    check(all(previous[k]==out[k] for k in ["counts","outputs","restores","records","receipts","categories"]))
    for y in YEARS:
        check(previous["years"][str(y)]["cost"]==out["years"][y]["cost"])
    totals = {}
    for k,v in roles.items():
        meters = [r["meter"] for r in v]
        totals[k] = dict(cpu_us=sum(map(use,meters)),wall_ns=sum(m["elapsed"] for m in meters),
                         peak_bytes=max(m["after"]["memory.peak"] for m in meters),
                         evidence=digest(wire(v)))
    waits = [v for r in relay for v in r["wait_ns"]]
    by_phase = {}
    for key in ("exchange_ns","service_ns"):
        side = "ac" if key=="exchange_ns" else "b"
        seq = [x for item in roles[side] for x in item["result"][key]]
        by_phase[key] = [sum(seq[::2]),sum(seq[1::2])]
    check(len(waits)==192)
    by_phase["wait_ns"] = [sum(waits[::2]),sum(waits[1::2])]
    network = dict(endpoints=totals,pairs=by_phase,relay=digest(wire(relay)),
                   relay_max_ns=max(waits),runtime_ns=sum(r["runtime_ns"] for r in relay),
                   startup_ns=sum(r["ready"] for r in relay))
    return dict(negative=negative(roles["ac"][0],roles["b"][0],relay[0]),report=out,network=network)


if __name__=="__main__":
    print(json.dumps(audit(Path(sys.argv[1]) if sys.argv[1:] else None),sort_keys=True,indent=2))
