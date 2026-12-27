"""Replay the fixed routing rule at multiple interaction ranks without reselecting a graph."""
from itertools import chain
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns as clock
import numpy as np

from massive_cell import respond
from massive_curvature_fit import RANKS,compact,corrected,decode,encode,restore
from massive_graph import N,FRONT,combine,graph_mask
from massive_match import third
from massive_panel import body,digest,require
from massive_prior import external
from massive_residual import ROOT,rebuild


def compare(task,table,exact,data,selected,dev=False):
    if dev:
        x = data.x[N:FRONT]
        y = task.action[N:FRONT]
        dest = task.peer[N:FRONT]
        seen = np.ones(len(y),dtype=bool)
    else:
        x = data.examples
        y = data.y
        ids = np.repeat([k for k,_ in data.description["selection"]],10)
        seen = data.language<4
        dest = np.where(seen,data.language,ids%4)
    prior = respond(x@data.p,task.owner)
    def assemble(policy,method,route):
        vectors = {}
        for i in set(route):
            models,mask = policy[i]
            after = respond(x@models[method],task.owner)
            vectors[i] = np.where(mask[prior]&mask[after],after,prior)
        return combine(vectors,route,dest)

    out = {}
    for variant,route in [("sparse",graph_mask(selected)),("full",(15,)*4)]:
        answer = assemble(exact,"exact",route)
        vals = {}
        for k in ["quantized","unrounded","exact"]:
            v = answer if k=="exact" else assemble(table,k,route)
            vals[k] = [int((v[seen]==y[seen]).sum()),int((v[~seen]==y[~seen]).sum()),
                       int((v!=answer).sum()),int(((v!=answer)&(v==y)).sum()),
                       int(((v!=answer)&(answer==y)).sum())]
            if k=="quantized":
                vals["code"] = digest(v.tolist())
        out[variant] = vals
    return out


def keep(delta):
    return delta[2]<0 and min(delta[:2])>=0


def study(cohort=None):
    base,(task,demo,states,selected,exact) = rebuild()
    require(selected==(1,3,0,2),"training graph")
    data = external(task)
    packets = json.loads((ROOT/"massive_residual_offers.json").read_bytes())
    tests = {"dev":data,"v":data,"t":third(task)} if cohort is None else {"f":cohort(task)}
    scores = {}
    error = {}
    bound = {}
    extra = {}
    for rank in RANKS:
        w,norms,headers = corrected(data,states,packets,rank)
        key = str(rank)
        error[key] = {s:[v["quantized"][0],v["unrounded"][0]] for s,v in norms.items()}
        if rank==8:
            bound = norms
            extra = headers
        scores[key] = {n:compare(task,w,exact,x,selected,n=="dev") for n,x in tests.items()}
    baseline = error["0"]["15"][0]
    changes = {}
    for k in tests:
        for graph in ("sparse","full"):
            def get(r):
                return scores[r][k][graph]["quantized"]
            diff = [a-b for a,b in zip(get("8")[:3],get("0")[:3],strict=True)]
            changes[k+"_"+graph] = [diff,keep(diff)]
    return dict(frozen=base["ref"],graph=selected,summary=changes,
                weight=error["8"]["15"][0]<=baseline/2,scores=scores,errors=error,bounds=bound,frames=extra)


def benchmark():
    _,(_,_,states,selected,_) = rebuild()
    packets = json.loads((ROOT/"massive_residual_offers.json").read_bytes())
    local = [v[3][:3840].reshape(60,64).T/1024 for v in states]
    def emit():
        return [encode(g,p,8) for (g,*_),p in zip(states,packets,strict=True)]
    blobs = emit()
    def unpack():
        return [decode(b,p,8) for b,p in zip(blobs,packets,strict=True)]
    vs = unpack()
    rows = [[i,j] for i,j in enumerate(selected)]
    def sparse(fn):
        return [fn([vs[q] for q in row],[local[q] for q in row]) for row in rows]
    ops = {"encode_four":emit,"decode_four":unpack,
           "four_adds":lambda:[local[i]+local[j] for i,j in rows],
           "four_dense":lambda:sparse(restore),"four_dual":lambda:sparse(compact),
           "one_full_dense":lambda:restore(vs,local),"one_full_dual":lambda:compact(vs,local)}
    samples = {n:[] for n in ops}
    names = list(ops)
    for fn in ops.values():
        fn()
    for trial in range(21):
        shift = trial%len(ops)
        seq = names[shift:]+names[:shift]
        for k in seq:
            start = clock()
            out = ops[k]()
            samples[k].append(clock()-start)
            if k=="encode_four":
                require(out==blobs,"repeatability")
    return dict(ns=samples,median={k:median(v) for k,v in samples.items()})


if __name__=="__main__":
    if len(sys.argv)==1:
        result = study()
    elif sys.argv[1:]==["clock"]:
        result = benchmark()
    else:
        require(sys.argv[1:]==["fourth"],"mode")
        from massive_guard import fourth
        result = study(fourth)
    sys.stdout.buffer.write(body(result)+b"\n")
