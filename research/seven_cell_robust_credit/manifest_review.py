"""Reconstruct the placement-controlled trials from the confirmed limits and receipts."""
import json

from cache_tasks import require
from deferred_release_check import audit
from settle_payer_review import read

SCHEDULE = [("matching",0),("manifest",0),("manifest",1),("matching",1),
            ("matching",2),("manifest",2),("manifest",3),("matching",3)]


def review():
    a,b = read("version_build"),read("manifest_build")
    require(a["sha"]==b["before"] and b["sha"]!=a["sha"] and a["profile"]==b["profile"] and
            a["dependencies"]==b["dependencies"] and a["jobs"]==b["jobs"],"profiles")
    test = read("manifest_tests")
    require(test["passed"]==test["count"]==57 and not test["skips"] and test["fmt"] and
            test["source"]==b["source"] and len(set(test["added"]))==4,"fleet")
    left,right = read("version_suite"),read("manifest_suite")
    require(left["sha"]==a["sha"] and right==dict(left,sha=b["sha"]) and len(right["passed"])==24,"tests")
    old = read("version_calls")["records"][0]
    probe = read("manifest_calls")
    require(probe["images"]==[a["sha"],b["sha"]] and len(probe["records"])==4,"diagnostic")
    for q in probe["records"]:
        require(q["manifest"]>0 and q["receipt"]==old["receipt"] and
                q["transcript"]==old["transcript"],"same request")
    reports = dict(matching=audit("matching",a["sha"]),manifest=audit("manifest",b["sha"]))
    pairs = []
    for key,i in SCHEDULE:
        q = reports[key]["batches"][i]
        pairs.append([key,q["mode"],q["timely"],q["cpu_us"],q["available_ns"][1]])
    delta = {k:sum(h["cpu_us"] for h in reports["manifest"]["batches"] if h["mode"]==k)
             -sum(h["cpu_us"] for h in reports["matching"]["batches"] if h["mode"]==k)
             for k in ("value","clock")}
    return dict(pairs=pairs,delta_cpu_us=delta,passed=reports["manifest"]["passed"] and max(delta.values())<0,
                opens=[q["manifest"] for q in probe["records"]],details=reports)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
