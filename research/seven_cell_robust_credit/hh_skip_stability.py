"""Check which per-arm timing gains survive symmetric pairing and wave deletion."""
import json
from pathlib import Path
from statistics import median

from meter_source import HERE,check


def summarize(host):
    records = json.loads((HERE/f"hh_skip_{host}.json").read_bytes())["rows"]
    pairs = {}
    for r in records:
        arm = r["key"][1]
        for metric in ("cpu_us","wall_ns"):
            ab = [[t[metric] for t in r["results"] if t["mode"]==mode] for mode in ("A","B")]
            values = pairs.setdefault(arm,{}).setdefault(metric,[])
            values.extend(a-b for a,b in zip(*ab,strict=True))
    results = {}
    for arm,metrics in pairs.items():
        result = results[arm] = {}
        for k,v in metrics.items():
            check(len(v)==6,"pairs")
            periods = [v[j]+v[j+1] for j in (0,2,4)]
            result[k] = dict(strict=sum(x>0 for x in v),median=median(v),minimum=min(v),maximum=max(v),
                             total=sum(v),remaining_min=sum(v)-max(v),omit_wave_min=sum(v)-max(periods))
    return results


if __name__=="__main__":
    print(json.dumps({name:summarize(name) for name in ("rog","pocket")},indent=2,sort_keys=True))
