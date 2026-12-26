from fractions import Fraction
import json
from statistics import median

from ..direct_absolute.report import bytes_per_path,comparison,contrast,profile as original
from .lock import HERE
from .replay import METHODS,MODES


def read(path):
    return json.loads((HERE/path).read_text())


def profile(clock,mode,method,axis):
    if "raw_sha256" not in clock:
        return original(clock,mode,method,axis)
    return [dict(zip(clock["fields"],row,strict=True)) for row in clock["metrics"][mode][method][axis]]


def paired(clock,mode,axis):
    costs = {k:profile(clock,mode,k,axis) for k in METHODS}
    out = {}
    for key,rows in costs.items():
        ref = {"hia_once":"h0_once","c_once":"c0_once"}.get(key,"raw")
        med = {k:round(median(r[k] for r in rows)/1e6,5) for k in rows[0]}
        record = {}
        for field in ("encode","decode","codec","service"):
            values = contrast(rows,costs[ref],field)
            if key!=ref:
                ratios = [a[field]/b[field] for a,b in zip(rows,costs[ref],strict=True)]
                values.update(median_ratio=round(median(ratios),6),worst_ratio=round(max(ratios),6))
            record[field] = values
        out[key] = dict(med=med,reference=ref,**record)
    return out


def startup(clock,name):
    k = name.split("_")[0]
    info = clock["build"]
    return info["table"][1]+info["children_cpu"][k]+sum(t[1] for t in info[k].values())


def deploy(data,clocks,mode,method,rate):
    old,new = [bytes_per_path(data,mode,k) for k in ("raw","absolute")]
    gains = [Fraction((a["total"]-b["total"])*8000,rate) for a,b in zip(old,new,strict=True)]
    extra,net = [],[]
    for clock in clocks:
        a,b = [profile(clock,mode,k,1) for k in ("raw",method)]
        diff = [v["codec"]-u["codec"] for u,v in zip(a,b,strict=True)]
        extra.append(sum(diff))
        net.append([g-d for g,d in zip(gains,diff,strict=True)])
    limit = [round(float(sum(gains)*rate/x),6) if x>0 else None for x in extra]
    value = min(sum(row)/len(row) for row in net)
    cold = max(startup(c,method) for c in clocks)
    return dict(threshold=limit,startup_ms=round(cold/1e6,5),mean_ms=round(float(value/10**6),5),
                minimum=int(cold//value)+1 if value>0 else None,
                both_win=sum(min(row)>0 for row in zip(*net,strict=True)))


if __name__=="__main__":
    data = read("results.json")
    clocks = [read(f) for f in ("timing.json","timing_repeat.json")]
    for mode in MODES:
        print(mode,comparison(data,mode))
        for k in ("hia_once","c_once"):
            for rate in (1,10):
                print(mode,k,rate,deploy(data,clocks,mode,k,rate))
    for clock in clocks:
        print({k:v for k,v in clock.items() if k not in ("panels","metrics")})
        for mode in MODES:
            for i,metric in enumerate(("wall","cpu")):
                for k,v in paired(clock,mode,i).items():
                    print(mode,metric,k,v)
