"""Annual lock from prior releases, new A/B and earlier full calendar observations."""
from collections import Counter
import json
import os
from pathlib import Path
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from calendar_method import ANCHOR,PATHS,candidates,menus,pack,pick_b,static,valid
from calendar_numeric import Device,PIN as NATIVE
from calendar_source import OLD,SITES,YEARS,year_key
from day_transfer import context,moments
from deferred_check import HERE,wire
from fremont_reference import recorded
from grow_learn import threshold
from grow_stage import PARAMS,boost,delta,sklearn_version,start
from hour_numeric import Kernel,PIN as HOUR
from metro_fit import inputs,write
from retention_search import IMAGE
from scale_audit import check
from settle_split_check import digest

FILES = ("day_transfer.py","shrink_study.py","calendar_method.py","calendar_numeric.py",
         "calendar_fit.py","calendar_source.py","calendar_actions.py","calendar_grade.py",
         "calendar_select.py","hour_search.py","grow_stage.py","grow_learn.py","grow_temporal.py",
         "metro_source.py","metro_fit.py","hour_numeric.py","retention_search.py","CALENDAR_PLAN.md")


def prior(year):
    check(year in YEARS)
    if year==2020:
        return {k:ANCHOR for k in PATHS+("parent","local","frozen")},None
    prev = recorded(f"calendar_release{year-1}.json")
    stage = recorded(f"calendar_stage{year-1}.json")
    check(prev["year"]==stage["year"]==year-1 and prev["stage"]==digest(wire(stage)))
    before = {k:valid(v) for k,v in prev["next"].items()}
    check(set(before)==set(PATHS+("parent","local","frozen")))
    return before,digest(wire(prev))


def memory(year,original,history):
    old = recorded("metro_c.json")
    result = np.zeros((2,2,36,36))
    names = {}
    for y in range(2016,year):
        def incorporate(slot,key,folder,reference):
            sample,req,yval,_ = inputs(folder,reference,key,"C")
            check(sample and req)
            rec = context(req)
            for i in range(2):
                result[slot,i] += moments(rec,yval,bool(i))
            names[key] = [len(req),reference[key+"C"]["sha256"]]
        for site in OLD:
            incorporate(0,f"{site}_{y}",original,old)
        if y>=2020:
            known = recorded(f"calendar_release{y}.json")
            ref = recorded(f"calendar_c{y}.json")
            check(digest(wire(ref))==known["observed"])
            for site in SITES:
                key = year_key(site,y)
                if key in known["sites"]:
                    incorporate(1,key,history/str(y)/"C",ref)
    check(len(names)>=20 and np.isfinite(result).all())
    return result,dict(files=len(names),hours=sum(v[0] for v in names.values()),digest=digest(wire(names)))


def current(year,trial):
    reference = recorded(f"calendar_ab{year}.json")
    path = trial/str(year)/"AB"
    check(len(reference)==10 and {p.name for p in path.iterdir()}=={k+".csv" for k in reference})
    raw,cuts,missing = {},{},{}
    for s in SITES:
        key = year_key(s,year)
        a = inputs(path,reference,key,"A")[0]
        b,req,values,_ = inputs(path,reference,key,"B")
        reasons = [k for k,v in (("A",a),("B",b)) if not v]
        if len({stamp[:10] for stamp,_ in req})<10:
            reasons.append("dates")
        if reasons:
            missing[key] = reasons
            continue
        raw[key] = req,dict(zip([s for s,x in req],values,strict=True))
        cuts[key] = dict(cut=threshold(req))
    check(raw)
    return raw,cuts,missing,digest(wire(reference))


def fit(year,original,trial,cache,api):
    t = start()
    codes,prev = prior(year)
    data,age = memory(year,original,trial)
    raw,cuts,missing,ab = current(year,trial)
    timer = {"archive":delta(t)}
    t = start()
    trees,hashes = boost(cuts,raw,cache)
    timer["boost"] = delta(t)
    t = start()
    prepared = {key:pack(req,cache) for key,(req,_) in raw.items()}
    timer["shared"] = delta(t)
    recipes = menus(codes)
    details,timer["candidates"],positions = candidates(recipes,data,prepared,api)
    response = {k:[labels[s] for s,_ in req] for k,(req,labels) in raw.items()}
    choice = pick_b(positions,response)
    check(api.calls["adjust"]==len(recipes)*sum(len(x) for x in response.values()))
    stamp = dict(year=year,prior=prev,inputs=age,ab=ab,missing=missing,
                 parameters=dict(numpy=np.__version__,sklearn=sklearn_version,tree=PARAMS),
                 implementation={k:digest((HERE/k).read_bytes()) for k in FILES},
                 images=dict(gepa=IMAGE,calendar=NATIVE,hour=HOUR),
                 incoming={k:list(v) for k,v in codes.items()},models=details,
                 B=choice,trees=hashes,training_hours=sum(len(x) for x in response.values()),
                 calls=dict(calendar=dict(api.calls),hour=dict(cache.calls)))
    return stamp,timer,(recipes,data,cuts,trees)


if __name__=="__main__":
    os.umask(0o077)
    year,original,trial,hour,native,elapsed = sys.argv[1:]
    cache = Kernel(Path(hour))
    api = Device(Path(native))
    try:
        with threadpool_limits(limits=1):
            report,timer,models = fit(int(year),Path(original),Path(trial),cache,api)
            write(elapsed,timer)
            sys.stdout.buffer.write(wire(report))
    finally:
        api.close()
        cache.close()
