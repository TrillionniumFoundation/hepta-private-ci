"""Use synthetic counts and the previously released archive only."""
from datetime import datetime,timedelta
import json
import os
from pathlib import Path
import random
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from calendar_actions import predict
from calendar_fit import Device,Kernel,boost,memory,prior,threshold
from calendar_grade import account
from calendar_method import menus,pack,candidates,pick_b,rank,fit
from calendar_select import decide
from calendar_source import SITES,year_key
from deferred_check import wire
from retention_search import engine
from scale_audit import check
from settle_split_check import digest


def fixture(start,n,id):
    rng = random.Random(start.month*111+id)
    source = {(i,h):rng.randint(0,200)*(1+int(5<h<20))+4*id for i in range(-7,n) for h in range(24)}
    rows = []
    labels = {}
    for j in range(n):
        for h in range(24):
            if rng.random()<.09:
                continue
            s = (start+timedelta(days=j,hours=h)).isoformat(timespec="hours")
            x = source[j-7,h]
            rows.append([s,x])
            labels[s] = abs(x-source[j,h])
    return rows,labels


def run(year,history,cache,api,lib):
    mem,age = memory(year,history,None)
    codes,prev = prior(year)
    raw = {year_key(s,year):fixture(datetime(year,5,1),36,i) for i,s in enumerate(SITES)}
    cut = {k:dict(cut=threshold(req)) for k,(req,_) in raw.items()}
    trees,hashes = boost(cut,raw,cache)
    points = {k:pack(req,cache) for k,(req,_) in raw.items()}
    methods = menus(codes)
    detail,_,actions = candidates(methods,mem,points,api)
    score = pick_b(actions,{k:list(y.values()) for k,(_,y) in raw.items()})
    stage = dict(year=year,models=detail,B=score)
    batch = {year_key(s,year):fixture(datetime(year,9,1),37,i) for i,s in enumerate(SITES)}
    public = dict(year=year,requests={k:v[0] for k,v in batch.items()})
    hidden = dict(shown=digest(wire(public)),answer={k:list(v[1].values()) for k,v in batch.items()})
    ans,_ = predict(year,public,(methods,mem,cut,trees),cache,api)
    ans["stage"] = digest(wire(stage))
    sites,table = account(public,hidden,ans,stage)
    selection,_ = decide(stage,table,lib,api)
    key = sorted(batch)[0]
    code = methods["H2"]
    b = fit(code,mem)
    prefix = batch[key][0][:100]
    date = prefix[-1][0][:10]
    prefix = [v for v in prefix if v[0][:10]!=date]
    local = rank(code,b,pack(prefix,cache),api)
    check(local==[i for i in ans["actions"]["H2"][key] if i<len(prefix)])
    prior_actions = ans["actions"]["H2"][key]
    ans["actions"]["H2"][key] = []
    try:
        account(public,hidden,ans,stage)
    except ValueError:
        pass
    else:
        raise ValueError("missing operation accepted")
    ans["actions"]["H2"][key] = prior_actions
    check(len(menus(selection["next"]))==31)
    return dict(archive=age,synthetic=sum(v["hours"] for v in sites.values()),
                digest=digest(wire(ans)),paths=selection["index"],calls=api.calls,
                actual_calls={k:v["info"]["calls"] for k,v in selection["search"].items()})


if __name__=="__main__":
    os.umask(0o077)
    original,hour,native,gepa = map(Path,sys.argv[1:])
    cache,api = Kernel(hour),Device(native)
    try:
        with threadpool_limits(limits=1):
            print(json.dumps(run(2020,original,cache,api,engine(gepa)),sort_keys=True,indent=2))
    finally:
        cache.close()
        api.close()
