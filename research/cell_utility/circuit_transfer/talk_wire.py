"""Replay a fixed 41-graph suite and joint fit under the same lossless wire format."""
import json
from pathlib import Path
import sys
from time import process_time_ns as tick
import zlib

import numpy as np

from talk_codec import compress,convert,frame,inflate,restore,same
from talk_compact import assess
from talk_data import HERE,need
from talk_fit import wire
from talk_hub import Blocks,upload
from talk_hub_run import gate,inputs,name,plans
from talk_relay import SHAPES,merge,route
from talk_topology import counts,layout,manifest,propose
from talk_words import answer,system


def topology(xs,plan):
    if plan is None:
        return np.zeros(2048,dtype="<u2"),0,0
    groups,price = layout(xs,*plan)
    frames = []
    def add(buf):
        f = compress(buf)
        need(zlib.decompress(f[4:])==buf)
        frames.append((len(buf),len(f)))
    for x in xs:
        if price["freq"]:
            add(counts(x))
        if price["notice"]:
            add(np.flatnonzero(groups==0).astype("<u2").tobytes())
        if price["proposals"]:
            add(propose(x,groups!=0))
        add(groups.astype("<u2").tobytes())
    raw = sum(a for a,_ in frames)
    need(raw==sum(price.values()))
    return groups,raw,sum(b for _,b in frames)


def attempt(workers,active,plan,g,b,z,truth,prior):
    stamp = tick()
    group,control,top_bytes = topology([x[:,:-8] for x,_ in workers],plan)
    mapped = tick()
    if plan is not None:
        need(manifest(group)["topology"]==prior["topology"])
    packets = [upload(x,y,active,group)[0] for x,y in workers]
    raw = control+sum(len(v) for p in packets for v in p)
    if plan is not None:
        need(raw==prior["wire"])
    made = tick()
    shapes = SHAPES
    exact = [tuple(convert(v,s) for v,s in zip(p,shapes)) for p in packets]
    costs,frames = [],[]
    for matrices in exact:
        parts = [frame(q) for q in matrices]
        costs.append(sum(v for v,_ in parts))
        frames.append([buf for _,buf in parts])
    paid = tick()
    decoded = [tuple(inflate(f,s) for f,s in zip(p,shapes)) for p in frames]
    received = tick()
    for qs,rr in zip(exact,decoded):
        for q,r in zip(qs,rr):
            same(q,r)
    model = Blocks(group,len(active))
    for pair in decoded:
        model.receive(tuple(restore(q) for q in pair))
    combined = tick()
    w = model.solve(64)
    solved = tick()
    model.check(g,b)
    values = assess(answer(z,w,active),truth)
    need(all(prior[k]==v for k,v in values.items()))
    payload = [sum(map(len,p)) for p in frames]
    report = dict(**values,raw=raw,delta=control+sum(costs),control=top_bytes,wire=top_bytes+sum(payload),
                  payload=payload)
    profile = [mapped-stamp,made-mapped,paid-made,received-paid,combined-received,solved-combined]
    return report,profile,decoded


def run(train,y,source,z,truth):
    previous = json.loads((HERE/"talk_hub.json").read_bytes())
    workers = [(train[source==i],y[source==i]) for i in np.unique(source)]
    g,b,active = system(train,y)
    need(len(workers)==16 and len(active)==157)
    baseline,clock,peers = attempt(workers,active,None,g,b,z,truth,previous["exact"])
    need(baseline["raw"]==previous["full"])
    rows,times = {},{}
    for plan in plans():
        k = name(plan)
        row,c,_ = attempt(workers,active,plan,g,b,z,truth,previous["rows"][k])
        row["passes"] = gate(row,baseline,baseline["wire"])
        rows[k],times[k] = row,c
    total = merge(peers)
    # Compare aggregates in the uncentered coordinates.
    need(np.array_equal(total[0].toarray(),np.triu(g[:-1,:-1])))
    need(np.array_equal(total[1].toarray(),b))
    groups,speed = route(peers,total,baseline["payload"])
    return (dict(baseline=baseline,rows=rows,relay=groups,zlib=zlib.ZLIB_RUNTIME_VERSION),
            dict(full=clock,rows=times,relay=speed,
                 keys=["topology_rebuild","upload","encode","decode","verify_and_reduce","solve"]))


if __name__=="__main__":
    r,t = run(*inputs(*sys.argv[1:3]))
    Path(sys.argv[3]).write_text(wire(t))
    print(wire(r),end="")
