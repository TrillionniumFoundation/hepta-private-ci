import json
from statistics import median
import sys

from .lock import HERE
from .rectangles import METHODS


def storage(data):
    rows = [step["cost"] for panel in data["panels"].values() for step in panel]
    result = {}
    for name in METHODS:
        sizes = [row[name]["layout"] for row in rows]
        result[name] = dict(min=min(sizes),max=max(sizes),median=median(sizes),
                            abi_per_pass=sum(row[name].get("local_bytes",0) for row in rows))
    return result


def timings(clock):
    # Median over the three measured trials on each prefix, summed over 48 prefixes.
    cases = [v for p in clock["panels"].values() for v in p]
    work = {}
    for method in METHODS:
        stages = []
        for case in cases:
            trials = case["runs"][method][1:]
            stages.append({k:median(t[k] for t in trials) for k in trials[0]})
        work[method] = stages
    for method,stages in work.items():
        metrics = {k:round(sum(s[k] for s in stages)/1.e6,4) for k in stages[0]}
        print(method,metrics)
        for k in ("single","reduce","reuse"):
            paired = {}
            for baseline,others in work.items():
                if baseline==method:
                    continue
                wins = sum(v[k]<b[k] for v,b in zip(stages,others,strict=True))
                worst = max(v[k]/b[k] for v,b in zip(stages,others,strict=True))
                paired[baseline] = (wins,round(worst,5))
            print(" ",k,paired)
    totals = {k:round(sum(v[k] for v in cases)/1.e9,5) for k in ("input_schedule","reference")}
    print(totals,{k:clock[k]/1.e9 for k in ("binding","projection","total")})


if __name__=="__main__":
    print(storage(json.loads((HERE/"results.json").read_text())))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(path)
        timings(json.loads((HERE/path).read_text()))
