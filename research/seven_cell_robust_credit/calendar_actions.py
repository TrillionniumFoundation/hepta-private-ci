"""Rebuild the frozen annual fit in a new process, receive cached observations only."""
import json
import os
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from calendar_fit import Device,Kernel,fit
from calendar_method import STATIC,candidates,pack,static
from deferred_check import wire
from fremont_reference import recorded
from grow_stage import delta,start
from metro_fit import write
from scale_audit import check
from settle_split_check import digest


def predict(year,shown,models,cache,api):
    t = start()
    programs,data,cuts,trees = models
    rows = shown["requests"]
    check(set(shown)=={"requests","year"} and shown["year"]==year and rows and set(rows)<=set(cuts))
    prepared = {k:pack(req,cache) for k,req in sorted(rows.items())}
    before = api.calls["adjust"]
    timer = dict(shared=delta(t))
    report,timer["candidates"],actions = candidates(programs,data,prepared,api)
    spent = api.calls["adjust"]-before
    check(spent==len(actions)*sum(len(v) for v in rows.values()))
    t = start()
    actions.update({key:{} for key in STATIC})
    for k,req in sorted(rows.items()):
        controls = static(req,cuts[k]["cut"],trees[k],prepared[k][0],cache)
        for name in STATIC:
            actions[name][k] = controls[name]
    check(actions["anchor"]==actions["M8"])
    timer["controls"] = delta(t)
    out = dict(year=year,shown=digest(wire(shown)),actions=actions,adjust=spent,
               details=report,calendar=dict(api.calls),cache=dict(cache.calls))
    return out,timer


def apply(year,original,trial,hour,native,shown,elapsed,target):
    cache = Kernel(hour)
    api = Device(native)
    try:
        stamp,timing,models = fit(year,original,trial,cache,api)
        check(stamp==recorded(f"calendar_stage{year}.json"))
        out,timer = predict(year,json.loads(shown.read_bytes()),models,cache,api)
        check(all(rec["model"]==stamp["models"][k]["model"] for k,rec in out["details"].items()))
        out["stage"] = digest(wire(stamp))
        write(target,out)
        write(elapsed,dict(fit=timing,predict=timer))
        print("actions",out["adjust"],digest(target.read_bytes()))
    finally:
        api.close()
        cache.close()


if __name__=="__main__":
    os.umask(0o077)
    with threadpool_limits(limits=1):
        apply(int(sys.argv[1]),*map(Path,sys.argv[2:]))
