"""Reapply the same strict audits to per-process analytics version lookup."""
import json

from cache_tasks import require
from deferred_release_check import audit
from settle_payer_review import read

SCHEDULE = [("repeat",0),("version",0),("version",1),("repeat",1),
            ("repeat",2),("version",2),("version",3),("repeat",3)]


def review():
    changed = read("version_build")
    prior = read("prepaid_build")
    require(not changed["optimized"] and changed["before"]=="24086473b543e41f29d5f522120135c983fcc39756cedf8c3dd7a0b38502af08" and
            changed["sha"]!=prior["sha"] and changed["profile"]==prior["profile"],"profiles")
    test = read("version_tests")
    require(test["count"]==test["passed"]==101 and test["skips"]==0 and test["fmt"] and
            test["file"]==changed["source"]=="5b4c6d865946c9d8ebee6825e2b402f9d36f45465dc31f62907cd0c203b45f80","changed crate")
    before,after = read("prepaid_suite"),read("version_suite")
    require(before["sha"]==prior["sha"] and after==dict(before,sha=changed["sha"]) and
            len(after["passed"])==24,"independent tests")
    probes = read("version_calls")
    require(probes["images"]==[prior["sha"],changed["sha"]] and probes["order"]==[0,1,1,0],"order")
    attempts = probes["records"]
    require(len(attempts)==4 and len({x["transcript"] for x in attempts})==1 and
            len({x["receipt"] for x in attempts})==1,"question identity")
    calls = [x["probes"] for x in attempts]
    reduced = all(calls[a][k]>calls[b][k]>0 for a,b in [(0,1),(3,2)] for k in ["getconf","lsb_release"])
    reports = dict(repeat=audit("repeat",before["sha"]),version=audit("version",after["sha"]))
    pairs = []
    for name,i in SCHEDULE:
        entry = reports[name]["batches"][i]
        pairs.append([name,entry["mode"],entry["timely"],entry["cpu_us"],entry["available_ns"][1]])
    delta = {}
    for mode in ("value","clock"):
        values = [sum(b["cpu_us"] for b in reports[m]["batches"] if b["mode"]==mode)
                  for m in ("repeat","version")]
        delta[mode] = values[1]-values[0]
    cheaper = all(v<0 for v in delta.values())
    return dict(pairs=pairs,delta_cpu_us=delta,passed=reports["version"]["passed"] and reduced and cheaper,
                lower_cpu=cheaper,details=reports,probes=calls,reduced=reduced)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
