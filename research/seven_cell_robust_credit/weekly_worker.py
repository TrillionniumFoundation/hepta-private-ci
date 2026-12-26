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
from weekly_calendar import FIRST
from weekly_enrich import NAMES,features_for,more
from weekly_frozen import infer,load
from weekly_swap import LOCK,select
from weekly_train import digest,path,source_lock

FREEZE = "acdefb7077bc31a672c41377ce1aa1dc0084082099f10a8c6e6888d30d7febc0"


def book():
    raw = (HERE/"weekly_train.json").read_bytes()
    check(digest(raw)==FREEZE,"wrong training commitment")
    result = json.loads(raw)
    check(result["phase"]=="A+B" and result["primary"]=="extra_relative","scope")
    check(result["frozen"]==source_lock(),"sources")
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


def decide(g,table,inputs,previous,models,key,timings):
    old = []
    design = []
    start = time.perf_counter_ns()
    for (col,p,h),row in zip(table["prices_and_cuts"],inputs,strict=True):
        check(type(row)==list and len(row)==29 and type(row[0])==int and row[0]==col,"row")
        x = row[1:]
        check(all(type(v)==int and 0<=v<2**53 for v in x),"load range")
        old.append([int(v>h) for v in x])
        design.append(more(x,previous.get(col),p,FIRST.weekday()))
        previous[col] = x
    matrix = np.vstack(design)
    timings["feature"]["all"] += time.perf_counter_ns()-start
    predicted = {}
    actions = dict(parent=old)
    for name in NAMES:
        start = time.perf_counter_ns()
        check(table["files"][name]["width"]==features_for(name,matrix).shape[1],"width")
        s = infer(name,models[g,name],matrix).tolist()
        predicted[name] = s
        actions[name] = [select(key,row,[0]*28,b)[0] for row,b in zip(s,old,strict=True)]
        timings["rank"][name] += time.perf_counter_ns()-start
    return dict(scores=predicted,bits=actions)


def serve(root,native):
    handles = []
    timings = {k:Counter() for k in ("load","rank","feature")}
    try:
        tables = book()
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
    serve(*map(Path,sys.argv[1:]))
