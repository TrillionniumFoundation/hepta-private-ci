"""A restricted nonnegative Q24 temporal state and three controlled feature substitutions."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import Q, development, identity, moments, solve
from evaluate_compact import locked
from optimizers import run_arm
from prefix import DOMAINS, HERE, require

ARMS = ("base","clock","memory","both")
METHODS = ("direct","full_bp")
UPSTREAM = "c6784f36825e0376d7e6a105ec47ba88de3d42fc0c757d568d245f99d408042d"


def tick(h,symbol):
    """Decay 1/2, ties to even. No lateral inhibition or adaptive thresholds."""
    require(len(h)==16 and all(type(x) is int and 0<=x<=8*Q for x in h)
            and type(symbol) is int and 0<=symbol<=16,"tick")
    h = [(x>>1)+int(x%4==3) for x in h]
    if symbol!=16:
        h[symbol] += Q
    winners = sorted((i for i,n in enumerate(h) if n),key=lambda i:(-h[i],i))[:3]
    return h, sum(1<<i for i in winners)


def masks(data):
    last = data.x[:,:17]
    require(np.all(last.sum(axis=1)==1),"last symbol")
    symbols = last.argmax(axis=1)
    selected = np.zeros(len(symbols),dtype=np.uint16)
    for sl in data.blocks():
        require(0<sl.stop-sl.start<=256 and
                np.array_equal(data.step[sl],np.arange(sl.stop-sl.start)), "step")
        h = [0]*16
        for i in range(sl.start,sl.stop):
            h,selected[i] = tick(h,int(symbols[i]))
    return selected


def state(data,arm):
    require(arm in ARMS,"variant")
    if arm=="base":
        return data
    x = data.x.copy()
    # Compact columns 0..16 last, 17..32 seen, 33..34 role, 35..42 clock.
    if arm in ("clock","both"):
        require(((data.step>=0) & (data.step<256)).all(),"clock")
        x[:,35:43] = (data.step[:,None] >> np.arange(8)) & 1
    if arm in ("memory","both"):
        x[:,17:33] = (masks(data)[:,None] >> np.arange(16)) & 1
    return replace(data,x=x)


def digest(b):
    return sha256(b).hexdigest()


def fit(root,folder,output):
    folder.mkdir(exist_ok=False)
    manifest = locked()
    result = {"rust_source":UPSTREAM,"code":{f:digest((HERE/f).read_bytes())
                    for f in ("time_state.py","STATE_PLAN.md","optimizers_lock.json")}}
    for d in DOMAINS:
        cols,train,dev = development(root,d)
        base = identity(d,cols)
        require(base==manifest[d]["manifest"] and cols[:44]==list(range(1,45)),"base")
        stored = {}
        arms = {}
        for arm in ARMS:
            data,cal = state(train,arm),state(dev,arm)
            source = data.subset(data.teacher<2)
            prior = moments(source.x,source.y,source.actions)
            start = solve(prior)
            key = digest((arm+"|"+base+"|"+result["code"]["time_state.py"]).encode())
            report = {"profile":key,"methods":{}}
            for method in METHODS:
                best,records,snapshots,_ = run_arm(method,data,cal,prior,start)
                report["methods"][method] = {"step":best,"dev":records[best]["dev"]}
                for j,coef in enumerate(snapshots[best]):
                    if arm=="base":
                        require(digest(coef.tobytes())==manifest[d]["digest"][f"{method}_{best}_{j}"]
                                and best==manifest[d]["methods"][method]["selected"], "old model")
                    stored[f"{arm}_{method}_{j}"] = coef
                del snapshots
            arms[arm] = report
            print(d,arm,report["methods"]["full_bp"]["step"],flush=True)
        result[d] = {"arms":arms,"base":base,"digest":{k:digest(v.tobytes()) for k,v in stored.items()}}
        np.savez(folder/(d+".npz"),**stored)
    with output.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    fit(*(Path(arg) for arg in sys.argv[1:]))
