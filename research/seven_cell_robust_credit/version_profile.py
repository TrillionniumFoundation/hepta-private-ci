"""Reconstruct stage durations and pressure for the diagnostic, not the primary test."""
from collections import Counter
import json

from cache_tasks import require
from deferred_compare import BLOCKS,PINS,read
from deferred_release_check import COLUMNS
from settle_payer_review import read as build


def verify(mode,arm,image):
    q = read(f"{arm}_path_{mode}")
    require(q["mode"]==mode and q["receipt"]==PINS[mode] and q["binary"]==image,"pin")
    require(q["columns"]==COLUMNS and len(q["intervals"])==len(q["spans"])==8,"batch")
    aggregate = {}
    high = []
    for i,(slot,span) in enumerate(zip(q["intervals"],q["spans"],strict=True)):
        require(len(slot)==20 and span==list(map(sum,zip(*slot,strict=True))),"sum")
        for stage,d in zip(BLOCKS,slot,strict=True):
            require(len(d)==len(COLUMNS) and min(d)>=0,"duration")
            aggregate.setdefault(stage,Counter()).update(dict(zip(COLUMNS,d,strict=True)))
        high.append(max((r[0],i,j,BLOCKS[j]) for j,r in enumerate(slot)))
    require({k:[v["wall_ns"],v["usage_us"]] for k,v in aggregate.items()}==q["totals"],"regions")
    return dict(stages=q["totals"],maximum=max(x[0] for x in q["spans"]),longest_interval=max(high),
                cpu=sum(v[1] for v in q["spans"]),wall=sum(v[0] for v in q["spans"]),
                timely=sum(x[0]<=4*10**9 for x in q["spans"]),filesystem=q["filesystem"])


def review():
    out = {}
    for mode in ("clock","value"):
        old = verify(mode,"repeat",build("prepaid_build")["sha"])
        new = verify(mode,"version",build("version_build")["sha"])
        savings = {k:old["stages"][k][1]-new["stages"][k][1] for k in old["stages"]}
        require(sum(savings.values())==old["cpu"]-new["cpu"],"reconciliation")
        out[mode] = dict(old=old,new=new,saved_cpu_us=savings)
    return out


if __name__=="__main__":
    print(json.dumps(review(),sort_keys=True,indent=2))
