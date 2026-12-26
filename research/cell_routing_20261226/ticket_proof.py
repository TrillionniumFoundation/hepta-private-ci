"""Finite local certificates for the frozen candidate scorer and its unseen combinations."""
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from ticket_env import Goal, View, STATES, STOP, LIST, GET, CREATE, EDIT, RESOLVE, CLOSE, need, body, runtime
from ticket_fit import demonstrate,parameters,forward,Q

HERE = Path(__file__).resolve().parent


def local(g,old=-1,match=True,dirty=False,loaded=True,failure=False):
    goal = Goal("item","details",1,STATES[g],"done")
    v = View((goal,))
    if old>=0:
        v.known[goal.title] = dict(status=STATES[old],priority=1 if match else 2,id=42)
    if dirty:
        v.stale.add(goal.title)
    v.loaded = loaded
    v.failure = failure
    actions = v.candidates()
    need([a.op for a in actions]==list(range(len(actions))),"indices")
    return v.features(actions)


def types():
    for g in range(3):
        yield g,-1,True
        for old in range(g+1):
            for eq in (True,False):
                yield g,old,eq


def next_required(g,old,match):
    if old<0:
        return CREATE
    if not match:
        return EDIT
    if old<g:
        return RESOLVE if old==0 else CLOSE
    return STOP


def tick(x,w):
    if isinstance(w,list):
        return np.rint(forward(x.astype(float),w)[0]*Q).astype("<i8")
    return x.astype("<i8")@w


def margin(s,desired):
    return int(s[desired]-max(np.delete(s,desired)))


def certificate(w):
    first = [margin(tick(local(g,loaded=False),w),LIST) for g in range(3)]
    fresh = []
    clean_high = []
    done_high = []
    dirty = []
    rivals = []
    for g,old,eq in types():
        required = next_required(g,old,eq)
        for retry in (False,True):
            s = tick(local(g,old,eq,failure=retry),w)
            fresh.append(margin(s,required))
            clean_high.append(int(max(s[2:])))
            if required==STOP:
                done_high.append(int(max(s[2:])))
        if required in (EDIT,RESOLVE,CLOSE):
            for retry in (False,True):
                s = tick(local(g,old,eq,dirty=True,failure=retry),w)
                dirty.append(int(max(s[LIST],s[GET])))
                rivals.append(int(max(s[[STOP,CREATE,EDIT,RESOLVE,CLOSE]])))
    immediate = [a-max(r,max(clean_high)) for a,r in zip(dirty,rivals,strict=True)]
    # A fresh incomplete item may legitimately advance before a stale item is refreshed.
    residual = [a-max(r,max(done_high)) for a,r in zip(dirty,rivals,strict=True)]
    values = [min(first),min(fresh),min(residual)]
    return dict(tests=[len(first),len(fresh),len(residual)],min_ticks=values,
                strict=bool(min(values)>0),immediate_min=min(immediate))


def blocked(w,g):
    before = tick(local(g,loaded=False),w)
    loaded = []
    for dirty,failure in product((False,True),repeat=2):
        x = local(g,failure=failure)
        # Dirty here refers to another goal. The missing entry itself has no cached copy.
        x[STOP,2] = x[LIST,11] = int(dirty)
        scores = tick(x,w)
        loaded.append(int(max(scores[STOP],scores[LIST])-scores[CREATE]))
    return [int(before[LIST]-before[CREATE]),*loaded]


def check_shapes(w):
    # All 1..7 goal candidate array lengths. Probe the initial and missing
    # feature rows in different positions to detect shape-dependent floating drift.
    if not isinstance(w,list):
        return 0
    seen = {}
    for target in range(3):
        for dirty,failure in product((False,True),repeat=2):
            x = local(target,failure=failure)
            x[STOP,2] = x[LIST,11] = int(dirty)
            for row in x:
                seen[row.tobytes()] = row
        for row in local(target,loaded=False):
            seen[row.tobytes()] = row
    lengths = sorted({2+n+4*k for n in range(1,8) for k in range(n+1)})
    worst = 0
    for row in seen.values():
        original = int(tick(row[None,:],w)[0])
        for n in lengths:
            changed = tick(np.tile(row,(n,1)),w)
            worst = max(worst,int(np.max(np.abs(changed-original))))
    return worst


def run(api):
    buckets = demonstrate(api)
    models,masks,lock,_ = parameters(buckets,64)
    need(json.loads((HERE/"ticket_models.json").read_bytes())["64"]==lock,"frozen")
    rows = [r for b in buckets for t in b for r in t]
    novel = sum(int(((x[:,18]>0)&(x[:,21]>0)&((x[:,24]+x[:,25])>0)).sum()) for x,_ in rows)
    result = {"missing_to_advanced":novel,
              "subset":[certificate(v) for v in masks.values()]}
    for name,w in models.items():
        result[name] = dict(cert=certificate(w),
                            blocks=[blocked(w,g) for g in range(3)],shape_ticks=check_shapes(w))
    need(novel==0 and result["pair"]["cert"]["strict"],"witness")
    return result


if __name__=="__main__":
    print(body(run(runtime(sys.argv[1]))).decode())
