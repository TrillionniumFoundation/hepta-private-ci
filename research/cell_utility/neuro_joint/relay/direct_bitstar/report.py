from collections import Counter
import json
from statistics import mean,median
import sys

from ..direct_history.report import contrast
from .lock import HERE
from .protocol import ARMS


def paths(data,mode):
    return [results[mode] for group in data["panels"].values() for results in group]


def costs(data,mode):
    rows = paths(data,mode)
    ledger = [v for p in rows for v in p["ledger"]]
    traffic = sum((Counter(p["frames"]) for p in rows),Counter())
    fees = sum((Counter(p["bill"]) for p in rows),Counter())
    margins = [d for p in rows for d in p["margins"]]
    extras = {}
    if margins:
        for key,values in zip(("past","next"),zip(*margins,strict=True),strict=True):
            extras[key] = dict(mean=mean(values),positive=sum(x>0 for x in values),zero=values.count(0),
                               negative=sum(x<0 for x in values),low=min(values),high=max(values))
    return dict(traffic=dict(traffic),bill=dict(fees),changes=sum(v[0]!=v[1] for v in ledger),
                roots=mean(len(set(v[0] for v in p["ledger"])) for p in rows),
                edges=mean(p["pairs"] for p in rows),peak_root=mean(p["officer"] for p in rows),
                peak=mean(p["incident"] for p in rows),worst=max(p["incident"] for p in rows),
                credit=sum(v[2] for v in ledger),minimum=min(v[4] for v in ledger),
                conservative=min(v[5] for v in ledger),terminal=sum(p["ledger"][-1][3] for p in rows),
                **extras)


def quality(data,mode,subset,task):
    def scores(name,key):
        return [case[subset][task][key] for case in paths(data,name)]
    brier = scores(mode,"brier")
    return dict(brier=mean(brier),hit=mean(scores(mode,"hit")),
                fixed=contrast(brier,scores("fixed","brier")),cycle=contrast(brier,scores("cycle","brier")))


def profile(clock,method):
    cases = [paths[method] for p in clock["panels"].values() for paths in p["starts"]]
    measurements = []
    for case in cases:
        samples = []
        for trial in case:
            client,workers = trial["client"],trial["workers"]
            record = {"host_"+k:v for k,v in client.items()}
            record.update({k:v for k,v in workers.items() if not k.startswith("owner")})
            record["owner_peak"] = max(workers["owner"+str(i)] for i in range(8))
            record["cpu_both"] = workers["cpu"]+client["cpu"]
            record["codec"] = workers["encode"]+workers["decode"]
            samples.append(record)
        measurements.append({k:median(v[k] for v in samples) for k in samples[0]})
    return measurements


def timing(clock):
    print("whole",clock["total"]/1.e9,clock["binding"]/1.e9,clock["projection"]/1.e9,
          sum(v["reference"] for v in clock["panels"].values())/1.e9,clock["cluster"])
    times = {"_".join(arm):profile(clock,"_".join(arm)) for arm in ARMS}
    for key,rows in times.items():
        print(key,{field:round(median(v[field] for v in rows)/1.e6,4) for field in rows[0]})
        control = "cycle_hia" if key=="cycle_c" else "fixed_hia"
        for k in ("host_confirmed","cpu_both","owner_peak"):
            ratio = [t[k]/ref[k] for t,ref in zip(rows,times[control],strict=True)]
            print(key,control,k,sum(v<1 for v in ratio),round(median(ratio),5),round(max(ratio),5))


if __name__=="__main__":
    results = json.loads((HERE/"results.json").read_text())
    for mode in ("fixed","cycle","price"):
        print(mode,costs(results,mode))
        for subset in ("later","all"):
            for task in ("shared","edited"):
                print(mode,subset,task,quality(results,mode,subset,task))
    for path in sys.argv[1:] or ("timing.json","timing_repeat.json"):
        print(path)
        timing(json.loads((HERE/path).read_text()))
