from collections import Counter
import json
from statistics import mean,median

from .lock import HERE
from .protocol import ARMS


def read(p):
    return json.loads((HERE/p).read_text())


def costs(data,mode):
    rows = [entry[mode] for group in data["panels"].values() for entry in group]
    waves = [v for r in rows for v in r["ledger"]]
    return dict(traffic=dict(sum((Counter(r["frames"]) for r in rows),Counter())),
                bill=dict(sum((Counter(r["bill"]) for r in rows),Counter())),
                declarations=sum(v[-2] for v in waves),reduced=sum(v[-1] for v in waves),
                minimum=min(v[5] for v in waves),peak=mean(r["peak"] for r in rows),
                worst=max(r["peak"] for r in rows))


def profile(data,method):
    return [dict(zip(data["fields"],row,strict=True)) for row in data["metrics"][method]]


def paired(data,method,baseline="raw_hia"):
    rows = profile(data,method)
    control = profile(data,baseline)
    metrics = {k:round(median(r[k] for r in rows)/1e6,4) for k in rows[0]}
    ratios = {}
    for key in ("cpu_both","host_confirmed","host_total","lexical_cpu","owner_peak"):
        values = [r[key]/c[key] for r,c in zip(rows,control,strict=True)]
        ratios[key] = dict(wins=sum(x<1 for x in values),median=round(median(values),5),worst=round(max(values),5))
    return metrics,ratios


if __name__=="__main__":
    data = read("results.json")
    for mode in ("raw","absolute","held","drop"):
        print(mode,costs(data,mode))
    for t in ("timing.json","timing_repeat.json"):
        clock = read(t)
        print(t,{k:v for k,v in clock.items() if k not in ("fields","metrics","keys")})
        for a in ARMS:
            key = "_".join(a)
            print(key,paired(clock,key))
            if key not in ("raw_hia","absolute_hia"):
                print(key,"vs absolute",paired(clock,key,"absolute_hia")[1])
