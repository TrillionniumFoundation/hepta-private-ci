"""Integer scoring at the exact witness, using the model's own action history."""
import json
import os
from pathlib import Path
from math import lcm
from fractions import Fraction as F
import numpy as np
from .archive import need
from .model import clock
from .lexical import layout,collect
from .lexical_run import read,replay,RULES
from .score import count
from .fit import save
from .envelope import solve


def centered(x):
    return np.rint(1_000_000*(x-x[...,:1])).astype(np.int64)


def materialize(y,slopes,offsets,sizes):
    out = []
    start = 0
    for n in sizes:
        lines = []
        for j in range(start,start+n):
            lines.append((int(y[j]),list(zip(slopes[j].tolist(),offsets[j].tolist(),strict=True))))
        out.append(lines)
        start += n
    return out


def feed(test,slopes,offsets,stage,prev,x,t,expected):
    y = test["y"]
    sizes = test["sizes"]
    k = slopes.shape[1]
    den = lcm(x.denominator,t.denominator)
    weight,cost = int(x*den),int(t*den)
    out = np.full(len(y),-1,np.int32)
    teacher = out.copy()
    j = 0
    for n in sizes:
        state = k
        live = True
        for _ in range(n):
            for v,h in ((out,state),(teacher,prev[j])):
                logits = [a*weight+b*den-(cost if u else 0) for u,(a,b) in enumerate(zip(
                    slopes[j].tolist(),offsets[stage[j],h].tolist(),strict=True))]
                v[j] = logits.index(max(logits))
            need(not live or out[j]==teacher[j],"prefix")
            state = out[j]
            live &= state==y[j]
            j += 1
    free,given = (count(test,u,np.ones(len(sizes),bool),k) for u in (out,teacher))
    need(free["complete"]==given["complete"],"exact")
    need(expected is None or expected==free["complete"],"witness")
    return dict(scale=str(x),cost=str(t/1_000_000),free=free,given=given),out


def run(root):
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    old = json.loads((root/"lexical.json").read_bytes())
    train,_ = read(root,"train",labels,old["train"])
    test,_ = read(root,"test",labels,old["test"])
    k = len(labels)
    z = layout(test,k,False)
    w,r,_ = collect(layout(train,k,False),k)
    prior = old["rows"]["full"]
    need(r["trained"]==prior["trained"],"weights")
    rule = RULES["main"]
    raw = replay(test,z,w,rule)
    need(all(v==prior["scores"]["main"][p] for p,v in raw.items()),"baseline")
    matrix,width,y,prev,t,_ = z
    evidence = matrix@(w[0]*np.repeat(rule[0],width)[:,None])
    slopes,offsets = centered(evidence),centered(w[1])
    e = materialize(y,slopes,offsets[t,prev],test["sizes"])
    result,ns = clock(solve,e)
    info = dict(test=old["test"],weights=r["trained"],exposed=True)
    for key in ("individual","anchors"):
        info[key] = result[key]
    for key in ("base","scale","threshold","both"):
        c,x,u = result.get(key,(None,F(1),F(0)))
        info[key],out = feed(test,slopes,offsets,t,prev,x,u,c)
        if key=="base":
            state = np.full(len(test["sizes"]),k,np.int32)
            starts = test["sizes"].cumsum()-test["sizes"]
            free = np.full(len(y),-1,np.int32)
            for j in range(max(test["sizes"])):
                take = np.flatnonzero(test["sizes"]>j)
                ix = starts[take]+j
                free[ix] = (w[1][t[ix],state[take]]+evidence[ix]).argmax(axis=1)
                state[take] = free[ix]
            need(count(test,free,np.ones(len(starts),bool),k)==raw["free"],"float baseline")
            info["quantized_difference"] = int((free!=out).sum())
        print(key,x,u,info[key]["free"]["complete"],flush=True)
    save(root,"envelope.json",info)
    save(root,"envelope_ns.json",dict(geometry=ns))


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
