"""Check the fixed placement comparison, including failures of either CPU contrast."""
import json

from cache_tasks import HERE,require
from deferred_release_check import audit
from settle_payer_review import read

SCHEDULE = [("deep",0),("shallow",0),("shallow",1),("deep",1),
            ("deep",2),("shallow",2),("shallow",3),("deep",3)]


def review():
    image = read("version_build")["sha"]
    counts = json.loads((HERE/"path_counts.json").read_bytes())
    ref = read("version_calls")["records"][0]
    records = counts["series"]
    require(counts["binary"]==image and len(records)==4,"test image")
    for r,d,n in zip(records,[6,4,4,6],[48,34,34,48],strict=True):
        require(r["depth"]==d and r["length"]==n and
                all(r[key]==ref[key] for key in ("transcript","receipt")),"probes")
    calls = [r["calls"] for r in records]
    require(all(sorted(r)==sorted(calls[0]) and all(v>0 for v in r.values())
                for r in calls),"probe fields")
    contrasts = {k:[calls[b][k]-calls[a][k] for a,b in [(0,1),(3,2)]] for k in calls[0]}
    reports = {arm:audit(arm,image) for arm in ("deep","shallow")}
    pairs = []
    for name,i in SCHEDULE:
        entry = reports[name]["batches"][i]
        pairs.append([name,entry["mode"],entry["timely"],entry["cpu_us"],entry["available_ns"][1]])
    delta = {}
    for mode in ("value","clock"):
        values = [sum(b["cpu_us"] for b in reports[m]["batches"] if b["mode"]==mode)
                  for m in ("deep","shallow")]
        delta[mode] = values[1]-values[0]
    cheaper = all(v<0 for v in delta.values())
    return dict(pairs=pairs,delta_cpu_us=delta,passed=reports["shallow"]["passed"] and cheaper,
                lower_cpu=cheaper,details=reports,delta_calls=contrasts)


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
