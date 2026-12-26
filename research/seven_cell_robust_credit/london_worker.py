"""Streaming weekly ranker. Reads only a model directory, native kernel and old caches."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

from meter_source import HERE,check,packed
from quarter_bare import mapped
from london_index import ORIGIN
from london_risk import ARMS
from weekly_enrich import more
from weekly_frozen import load,traverse
from weekly_swap import LOCK,select
from london_train import NAMES,chain,digest,path,source_lock


def book(wave,freeze):
    raw = (HERE/f"london_fit{wave}.json").read_bytes()
    check(digest(raw)==freeze,"wrong training commitment")
    result = json.loads(raw)
    check(result["phase"]=="A+B" and result["primary"]=="M0","scope")
    check(result["frozen"]==source_lock(),"sources")
    check(result["selection"]["wave"]==wave and result["sequence"]==chain(wave)[1],"history")
    return result["training"]


def restore(folder,tables,timings):
    loaded = {}
    for g,table in enumerate(tables):
        check(table["group"]==g and table["seed"]==32150+g,"group")
        for name in NAMES:
            start = time.perf_counter_ns()
            model = table["files"][name]
            image = path(folder,g,name)
            check(image.is_file() and not image.is_symlink() and
                  image.stat().st_size==model["bytes"],"model file")
            loaded[g,name] = load(image,model["sha256"],model["width"])
            timings["load"][name] += time.perf_counter_ns()-start
    return loaded


def rank(v,base,level=None):
    estimate = v.mean(axis=0)
    if level is not None:
        estimate *= (1+level)
        estimate /= 1+estimate
    check(np.isfinite(estimate).all() and np.all((estimate>=0)&(estimate<=1)),"bounded")
    rounded = np.rint(1e6*estimate).astype(np.int64).reshape(-1,28)
    integer = (2*rounded+base)*32+np.arange(27,-1,-1)
    return np.argsort(np.argsort(integer,axis=1),axis=1)


def decide(g,table,inputs,previous,models,key,timings):
    old = []
    design = []
    start = time.perf_counter_ns()
    for (col,p,h),row in zip(table["prices_and_cuts"],inputs,strict=True):
        check(type(row)==list and len(row)==29 and type(row[0])==int and row[0]==col,"row")
        x = row[1:]
        check(all(type(v)==int and 0<=v<2**53 for v in x),"load range")
        old.append([int(v>h) for v in x])
        design.append(more(x,previous.get(col),p,ORIGIN.weekday()))
        previous[col] = x
    matrix = np.vstack(design)
    timings["feature"]["all"] += time.perf_counter_ns()-start
    mask = np.asarray(old)
    level = matrix[:,0]
    shared = {}
    for name in NAMES:
        start = time.perf_counter_ns()
        check(table["files"][name]["width"]==matrix.shape[1]==35,"width")
        shared[name] = np.stack([traverse(t,matrix) for t in models[g,name]])
        timings["tree"][name] += time.perf_counter_ns()-start
    a,b = shared["extra_direct"],shared["extra_relative"]
    predicted = {}
    actions = dict(parent=old)
    for name in ARMS:
        start = time.perf_counter_ns()
        if name=="D":
            scores = rank(a,mask)
        elif name=="R":
            scores = rank(b,mask,level)
        else:
            subset = np.arange(48)//8==int(name[1])
            check(subset.sum()==8,"allocation")
            scores = 7*rank(b[subset],mask,level)+16*rank(a[~subset],mask)
        s = scores.tolist()
        predicted[name] = s
        actions[name] = [select(key,row,[0]*28,b)[0] for row,b in zip(s,old,strict=True)]
        timings["rank"][name] += time.perf_counter_ns()-start
    return dict(scores=predicted,bits=actions)


def serve(root,native,wave,freeze):
    handles = []
    timings = {k:Counter() for k in ("load","rank","feature","tree")}
    try:
        tables = book(wave,freeze)
        check(len(tables)==10,"group count")
        models = restore(root,tables,timings)
        key = mapped(native,LOCK,"weekly",handles)["weekly_key"]
        previous = {}
        for w in range(5):
            for g in range(10):
                packet = json.loads(sys.stdin.buffer.readline(65536))
                check(set(packet)=={"sequence","cache"} and
                      packet["sequence"]==10*w+g,"missing, duplicate or reordered batch")
                reply = decide(g,tables[g],packet["cache"],previous,models,key,timings)
                reply["sequence"] = 10*w+g
                sys.stdout.buffer.write(packed(reply))
                sys.stdout.buffer.flush()
        check(not sys.stdin.buffer.read(1),"unconsumed batch")
        print(json.dumps(timings,sort_keys=True),file=sys.stderr)
    finally:
        while handles:
            os.close(handles.pop())


if __name__=="__main__":
    serve(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),sys.argv[4])
