"""Reconstruct measurement summaries from published observations, not aggregate flags."""
from hashlib import sha256
import json

from cache_tasks import HERE,require

PINS = {"value":"7fa1eb33c18931b7f25dea7423fab4ac0b5aef00718e6f6d0e0aefe17472aa63",
        "clock":"9abe4dd43553580eb278e4c37741bfa93c29327cd6e0e6d68281381f8ce059a8"}
LIMITS = {"cpu.max":"25000 100000","memory.max":"2147483648","memory.swap.max":"0","pids.max":"256"}
BLOCKS = ["admission"]+["A"]*6+["A_to_B"]+["remaining_B"]*9+["B_to_C","C_to_R","exit"]


def read(key):
    return json.loads((HERE/f"deferred_{key}.json").read_bytes())


def receipt(mode):
    raw = (HERE/f"deferred_{mode}.json").read_bytes()
    require(sha256(raw).hexdigest()==PINS[mode],"pinned fixture")
    q = json.loads(raw)
    require(q["mode"]==mode and [s["slot"] for s in q["slots"]]==list(range(8)),"allocation")
    totals = [[0,0,0] for _ in range(3)]
    for s in q["slots"]:
        require(s["receipts"] in (6,7) and len(s["events"])==17,"recovery and use")
        for i,(request,hit) in enumerate(s["events"]):
            require(request in (0,1) and hit in (0,1),"action")
            stage = (i>=6)+(i>=16)
            for a,value in enumerate([1,request,hit]):
                totals[a][stage] += value
    require(totals==[q["calls"],q["reads"],q["hits"]] and totals[0]==[48,80,8],"schedule")
    require(q["bytes"]==4*sum(totals[1]),"billing")


def scope(key,mode,image):
    r = read(key)
    require(r["mode"]==mode and r["report"]==PINS[mode] and r["binary"]==image,"binding")
    require(r["strict"] is True and r["turns"]==17,"load")
    for state in [r["initial"],r["final"]]:
        require(all(state[k]==v for k,v in LIMITS.items()),"group limits")
        require(int(state["memory.peak"])<=2**31 and int(state["pids.peak"])<=256 and
                state["memory.swap.peak"]=="0","observed peaks")
    slots = r["slots"]
    require([x["slot"] for x in slots]==list(range(8)),"exact coverage")
    wall = [x["available_ns"] for x in slots]
    cpu = [x["scope_us"] for x in slots]
    require(min(wall)>0 and min(cpu)>0 and r["complete_ns"]>=r["prepare_ns"]+sum(wall),"durations")
    require(sum(cpu)<=r["final"]["cpu"]["usage_usec"]-r["initial"]["cpu"]["usage_usec"],"CPU conservation")
    passed = [n<=4000000000 for n in wall]
    require([x["on_time"] for x in slots]==passed and sum(passed)==r["passed"],"deadline")
    return dict(available_ns=[min(wall),max(wall)],sum_ns=sum(wall),batch_ns=r["complete_ns"],
                cpu_us=sum(cpu),peak_bytes=int(r["final"]["memory.peak"]),
                peak_tasks=int(r["final"]["pids.peak"]),timely=sum(passed),passed=all(passed))


def trace(key,image):
    r = read(key)
    require(r["mode"]=="value" and r["receipt"]==PINS["value"] and r["binary"]==image,"timing image")
    require(len(r["wall_ns_and_scope_us"])==8,"timing coverage")
    matrix = {key:[0,0] for key in BLOCKS}
    for row in r["wall_ns_and_scope_us"]:
        for block,(ns,us) in zip(BLOCKS,row,strict=True):
            require(ns>=0 and us>=0,"durations")
            matrix[block][0] += ns
            matrix[block][1] += us
    require(matrix==r["totals"],"recomputed intervals")
    return {name:v[1] for name,v in matrix.items()}


def report():
    for mode in PINS:
        receipt(mode)
    a,b = read("builds")
    require(a["packages"]==[] and b["packages"]==["curve25519-dalek","ed25519-dalek"] and
            a["sha"]!=b["sha"] and a["dependencies"]==b["dependencies"],"build comparison")
    result = {}
    for mode in PINS:
        first = scope(mode+"_strict",mode,a["sha"])
        second = scope("fast_"+mode,mode,b["sha"])
        result[mode] = dict(original=first,packages=second,change_us=second["cpu_us"]-first["cpu_us"])
    result["passed"] = all(d["packages"]["passed"] for d in result.values())
    result["original_us"] = trace("timing",a["sha"])
    result["packages_us"] = trace("fast_timing",b["sha"])
    return result


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
