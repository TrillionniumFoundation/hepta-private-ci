"""Reapply both strict meters to the full-profile measurements in both orders."""
import json

from cache_tasks import require
from deferred_compare import PINS,read,receipt,report,scope,trace

PROFILE = ['inherits="dev"',"opt-level=2","debug-assertions=true","overflow-checks=true",
           "incremental=false","debug=0","codegen-units=16"]


def review():
    old = report()
    artifact = read("opt2_build")
    require(artifact["profile"]==PROFILE and artifact["sha"] not in
            [k["sha"] for k in read("builds")],"profile")
    result = {}
    count = 0
    for mode in PINS:
        receipt(mode)
        a,b = [scope(prefix+mode,mode,artifact["sha"]) for prefix in ["opt2_","opt2_again_"]]
        first = old[mode]["original"]
        count += a["timely"]+b["timely"]
        result[mode] = dict(initial=a,reversed=b,original_cpu_us=first["cpu_us"],
                            original_elapsed_ns=first["sum_ns"],
                            worst_ns=max(a["available_ns"][1],b["available_ns"][1]),
                            total_runs=16,passed=a["passed"] and b["passed"])
    result["timely"] = count
    result["passed"] = count==32
    if count<32:
        result["intervals_cpu_us"] = trace("opt2_timing",artifact["sha"])
    return result


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
