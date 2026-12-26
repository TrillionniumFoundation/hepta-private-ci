"""Weekly policy subprocess. The selected policies share frozen models with the controls."""
from collections import Counter
import json
import os
from pathlib import Path
import sys
import time

import numpy as np

from london_index import ORIGIN
from memory_context import features
from meter_source import HERE,check,packed
from quarter_bare import mapped
from retention_bound import LEVELS
from retention_search import ORDER as NAMES
from retention_train import chain,digest,path,source_lock
from weekly_frozen import infer,load
from weekly_swap import LOCK,select

POLICIES = ("G","P","H","inherited")


def book(wave,freeze):
    raw = (HERE/f"retention_fit{wave}.json").read_bytes()
    check(digest(raw)==freeze,"fit")
    obj = json.loads(raw)
    check(obj["phase"]=="A+B" and obj["wave"]==wave and obj["frozen"]==source_lock(),"source")
    check((obj["sequence"],obj["previous"],obj["k"])==chain(wave),"sequence")
    tables = obj["training"]
    for entry in tables:
        s = entry["search"]
        entry["deployed"] = dict(G=s["gepa"],P=s["P"],H=s["H"],
                                 inherited=s["choices"]["D"][LEVELS.index(obj["k"])])
        check(set(entry["deployed"].values())<=set(s["accepted"]),"ineligible")
    return tables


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
    start = time.perf_counter_ns()
    old = []
    design = []
    for (col,p,h),row in zip(table["prices_and_cuts"],inputs,strict=True):
        check(type(row)==list and len(row)==29 and type(row[0])==int and row[0]==col,"row")
        x = row[1:]
        check(all(type(v)==int and 0<=v<2**53 for v in x),"load")
        old.append([int(v>h) for v in x])
        history = previous.setdefault(col,[])
        design.append(features(x,history,p,ORIGIN.weekday()))
        history.append(x)
    timings["feature"]["all"] += time.perf_counter_ns()-start
    predicted = {}
    actions = dict(parent=old)
    for name in NAMES:
        start = time.perf_counter_ns()
        data = np.vstack([d[name] for d in design])
        scores = infer("extra_direct",models[g,name],data).tolist()
        predicted[name] = scores
        timings["tree"][name] += time.perf_counter_ns()-start
        start = time.perf_counter_ns()
        actions[name] = [select(key,row,[0]*28,b)[0] for row,b in zip(scores,old,strict=True)]
        timings["rank"][name] += time.perf_counter_ns()-start
    for name in POLICIES:
        actions[name] = actions[table["deployed"][name]]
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
