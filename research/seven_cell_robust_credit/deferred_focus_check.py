"""Reapply the same strict audits to the interleaved 2-package optimization trial."""
import json

from cache_tasks import require
from deferred_release_check import audit
from settle_payer_review import read

SCHEDULE = [("joint",0),("focus",0),("focus",1),("joint",1),
            ("joint",2),("focus",2),("focus",3),("joint",3)]


def review():
    changed = read("focus_build")
    prior = read("prepaid_build")
    require(changed["optimized"]==["codex-hepta-agentd","codex-hepta-learning-ledger"] and
            changed["sha"]!=prior["sha"] and changed["profile"]==prior["profile"],"profiles")
    before,after = read("prepaid_suite"),read("focus_suite")
    require(before["sha"]==prior["sha"] and after==dict(before,sha=changed["sha"]) and
            len(after["passed"])==24,"independent tests")
    reports = dict(joint=audit("joint",before["sha"]),focus=audit("focus",after["sha"]))
    pairs = []
    for name,i in SCHEDULE:
        entry = reports[name]["batches"][i]
        pairs.append([name,entry["mode"],entry["timely"],entry["cpu_us"],entry["available_ns"][1]])
    delta = {}
    for mode in ("value","clock"):
        values = [sum(b["cpu_us"] for b in reports[m]["batches"] if b["mode"]==mode)
                  for m in ("joint","focus")]
        delta[mode] = values[1]-values[0]
    return dict(pairs=pairs,delta_cpu_us=delta,passed=reports["focus"]["passed"],
                lower_cpu=all(v<0 for v in delta.values()),details=reports)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
