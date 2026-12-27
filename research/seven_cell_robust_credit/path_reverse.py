"""Cross over the two directory conditions once, keeping every timed slot."""
import json

from cache_tasks import HERE,require
from deferred_release_check import audit
from path_review import review
from settle_payer_review import read


def contrast(details,first):
    rows = []
    for i in range(4):
        d,s = [details[arm]["batches"][i] for arm in ("deep","shallow")]
        require(d["mode"]==s["mode"],"paired mode")
        rows.append(dict(mode=d["mode"],cpu_us=s["cpu_us"]-d["cpu_us"],
                         elapsed_ns=s["sum_ns"]-d["sum_ns"],timely=s["timely"]-d["timely"]))
    signs = -1 if first=="deep" else 1
    initial = {key:signs*rows[0][key] for key in ("cpu_us","elapsed_ns","timely")}
    delta = {mode:sum(r["cpu_us"] for r in rows if r["mode"]==mode) for mode in ("value","clock")}
    return dict(first=first,initial_minus_second=initial,shallow_minus_deep=rows,
                delta_cpu_us=delta,passed=details["shallow"]["passed"] and max(delta.values())<0)


def report():
    original = review()
    require(original==json.loads((HERE/"path_review.json").read_bytes()),"fixed first comparison")
    a = original["details"]
    b = {arm:audit("reverse_"+arm,read("version_build")["sha"]) for arm in ("deep","shallow")}
    one,two = contrast(a,"deep"),contrast(b,"shallow")
    require((one["passed"],one["delta_cpu_us"])==(original["passed"],original["delta_cpu_us"]),"agreement")
    combined = {arm:{k:a[arm][k]+b[arm][k] for k in ("total_ns","total_cpu_us","timely")} for arm in a}
    combined["delta_cpu_us"] = {k:one["delta_cpu_us"][k]+two["delta_cpu_us"][k] for k in ("value","clock")}
    return dict(original=one,reversal=two,details=b,combined=combined,recommend=one["passed"] and two["passed"])


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
