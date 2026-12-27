"""Delayed two-stage streaming. Save private halves, score later in a third process."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from fashion import save
from trace_freeze import BASES, DATA, N, source
from trace_native import Native, Q, START, add, mix
from writers import ensure, identity

FREEZE = "b206bae034a93d6b3a2ffe8fbc31688fd69d31ae91e34333305697e7aa64b37c"
LAGS = (1,16,128)
CUT = 1783


def inputs(folder):
    meta = (folder/"trace_freeze.json").read_bytes()
    ensure(sha256(meta).hexdigest()==FREEZE and json.loads(meta)["source"]==DATA,"wrong freeze")
    records = json.loads(meta)["streams"]
    streams = {}
    with np.load(folder/"trace_inputs.npz",allow_pickle=False) as f:
        for base in BASES:
            x = {}
            for name,key in records[base]["ids"].items():
                v = f[f"{base}_{name}"]
                ensure(v.dtype==np.dtype("<i8") and v.shape==(N,) and identity(v)==key,"predictions")
                x[name] = v.tolist()
            streams[base] = x
    return streams


def read_truth(src):
    label = int(src.readline().rsplit(b",",1)[-1])
    ensure(0<=label<10,"label")
    return label


def begin():
    return dict(states=[list(START) for _ in range(5)],freq=[[0,0] for _ in range(32)],
                settled=0,issued=0,rows=[],pending=[])


def settle(s,x,i,src,kernel):
    ensure(i==s["settled"] and s["pending"][0]==i and i<s["issued"],"pending order")
    y = int(read_truth(src)==x["guess"][i])
    v = x["view"][i]
    for index in (0,v+1):
        state = s["states"][index]
        args = state,x["raw"][i],x["g2"][i],y
        result = kernel.step(*args) if kernel else add(*args)
        s["states"][index] = list(result)
    freq = s["freq"][v*8+x["votes"][i]]
    freq[0] += 1
    freq[1] += y
    s["settled"] += 1
    s["pending"].pop(0)


def advance(s,x,src,delay,stop,kernel):
    for t in range(s["issued"],stop):
        if t>=delay:
            settle(s,x,t-delay,src,kernel)
        ensure(s["settled"]==max(0,t-delay+1),"read before availability")
        q,c,v = x["raw"][t],x["g2"][t],x["view"][t]
        a,h = s["freq"][v*8+x["votes"][t]]
        raw = (q*16+h*Q+(16+a)//2)//(16+a)
        row = [raw]
        for index in (0,v+1):
            state = s["states"][index]
            row.extend(kernel.predict(state,q,c) if kernel else mix(state,q,c))
        s["rows"].append(row)
        s["pending"].append(t)
        s["issued"] += 1
    if stop==N:
        for i in range(s["settled"],N):
            settle(s,x,i,src,kernel)
        ensure(not s["pending"] and not src.readline() and s["settled"]==N,"drain")


def run(phase,lib,root,data,out,pin):
    src = inputs(root)
    actual = source(data,"tes")
    kernel = Native(lib)
    previous = None
    if phase=="resume":
        raw = (out/"prefix.json").read_bytes()
        ensure(sha256(raw).hexdigest()==pin,"prefix changed")
        previous = json.loads(raw)
        ensure(previous["freeze"]==FREEZE and previous["phase"]=="start","prefix binding")
    else:
        ensure(phase=="start" and pin is None,"phase")
    sessions = {}
    for base,x in src.items():
        for delay in LAGS:
            key = f"{base}_{delay}"
            s = begin()
            with actual.open("rb") as fp:
                if previous:
                    # Recompute the released prefix only, without invoking HIA again.
                    advance(s,x,fp,delay,CUT,None)
                    ensure(s==previous["sessions"][key],"invalid recovery")
                    s = previous["sessions"][key]
                advance(s,x,fp,delay,N if previous else CUT,kernel)
            sessions[key] = s
    record = dict(freeze=FREEZE,parent=pin,phase=phase,sessions=sessions,
                  adds=kernel.updates,mixes=kernel.predictions)
    path = out/("final.json" if previous else "prefix.json")
    save(path,record)
    print(sha256(path.read_bytes()).hexdigest())


if __name__=="__main__":
    run(sys.argv[1],*map(Path,sys.argv[2:6]),sys.argv[6] if len(sys.argv)>6 else None)
