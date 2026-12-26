"""No target inputs until the seven source fits have been verified."""
from collections import defaultdict
import ctypes
import hashlib
import json
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np

from moments import native
from prefix import DOMAINS, read, split, task_root, root, Q
from transfer_domain.freeze import TEACHERS, empty_audit, project, matrix, fit
from transfer_domain.score import read_target
from transfer_domain.visibility import aligned
from .pairs import require, HERE, frame, run_native


def blocks(archive):
    raw = {}
    for domain in DOMAINS:
        for teacher in TEACHERS:
            ids,eps = read(archive,domain,teacher)
            keep = set(split(ids)[0])
            raw[domain+"_"+teacher] = [pair for e in eps if e["reward_info"]["reward"]==1
                and task_root(domain,e["task_id"]) in keep for pair in project(e,empty_audit())]
    lock = json.loads((HERE.parent/"transfer_domain/freeze.json").read_bytes())
    require({k:len(v) for k,v in raw.items()}==lock["sizes"],"source sizes")
    sets = dict(pooled=sum(raw.values(),[]))
    for teacher in TEACHERS:
        sets[teacher] = sum((v for k,v in raw.items() if k.endswith(teacher)),[])
    for name in raw:
        sets["no_"+name] = sum((v for k,v in raw.items() if k!=name),[])
    x,y = matrix(sets["pooled"])
    counts = {k:count(*matrix(v)) for k,v in sets.items()}
    for k,v in raw.items():
        surviving = counts["pooled"]-count(*matrix(v))
        require(np.array_equal(surviving,counts["no_"+k]),"deletion")
        counts["removed_"+k] = surviving
    full = {k:fit(v,False)[0] for k,v in sets.items()}
    require([root(full["pooled"])]==lock["head_commitments"]["pooled"],"source projection")
    return counts,full,x,y


def count(x,y):
    on = x[:,:64].T@y
    return np.stack([y.sum(axis=0)-on,on])


def normal(c):
    n0,n1 = c.sum(axis=2)
    h = np.empty((len(n0),2,2),dtype=float)
    h[:,0,0],h[:,0,1],h[:,1,0],h[:,1,1] = n0+n1+4,n1,n1,n1+4
    rhs = np.stack([c.sum(axis=0),c[1]],axis=1).astype(float)
    return h,rhs


def closed(c):
    a,b = c.astype(float)
    u,v = a.sum(axis=1,keepdims=True)+4,b.sum(axis=1,keepdims=True)
    d = u*(v+4)+4*v
    w = np.stack([(a*(v+4)+4*b)/d,(b*u-a*v)/d])
    return np.rint(w*Q).astype("<i4").tobytes()


def grad(c,steps):
    h,rhs = normal(c)
    # Per-system optimal fixed length for this two-dimensional SPD quadratic.
    eta = (2/np.trace(h,axis1=1,axis2=2))[:,None,None]
    w = np.zeros_like(rhs)
    for _ in range(steps):
        w += eta*(rhs-h@w)
    return np.rint(w.transpose(1,0,2)*Q).astype("<i4").tobytes()


def benchmark(x,y,c,lib,digest,expected):
    # The native artifact has already passed the guarded independent process.
    require(hashlib.sha256(lib.read_bytes()).hexdigest()==digest,"identity")
    call = ctypes.CDLL(str(lib)).f0
    call.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
    call.restype = ctypes.c_uint64
    def hia(tab):
        raw = frame(tab,4)
        output = ctypes.create_string_buffer(len(expected))
        scratch = ctypes.create_string_buffer(19)
        require(not call(raw,len(raw),output,len(expected),scratch,19),"call")
        return output.raw
    def disagreement(b):
        return int((np.frombuffer(b,dtype="<i4")!=np.frombuffer(expected,dtype="<i4")).sum())
    require(hia(c)==closed(c)==expected,"closed form disagreement")
    sizes = [1,10,100,1000,10000,100000]
    errors = {}
    for steps in sizes:
        errors[str(steps)] = disagreement(grad(c,steps))
        if not errors[str(steps)]:
            break
    funcs = dict(native=hia,closed=closed,one_step=lambda v:grad(v,1))
    times = defaultdict(list)
    for i in range(51):
        order = list(funcs)
        if i%2:
            order.reverse()
        for k in order:
            for full in (False,True):
                tick = time.perf_counter_ns()
                answer = funcs[k](count(x,y) if full else c)
                ns = time.perf_counter_ns()-tick
                require(disagreement(answer)==(errors["1"] if k=="one_step" else 0),"timed drift")
                if i:
                    times[k+("_from_rows" if full else "_from_counts")].append(ns)
    for _ in range(3):
        tick = time.perf_counter_ns()
        answer = grad(count(x,y),steps)
        times["last_gradient_from_rows"].append(time.perf_counter_ns()-tick)
        require(disagreement(answer)==errors[str(steps)],"gradient drift")
    return dict(median_ns={k:median(v) for k,v in times.items()},gradient_errors=errors,
                samples={k:len(v) for k,v in times.items()})


def diagnostics(c,w):
    # Exact objective gap in squared Q24 integers at each one-neighbour displacement.
    h,rhs = normal(c)
    h,rhs = h.astype(np.int64),rhs.astype(np.int64)
    slope = h@w.transpose(1,0,2)-Q*rhs
    options = [(i,j) for i in (-1,0,1) for j in (-1,0,1)]
    deltas = np.stack([2*(i*slope[:,0]+j*slope[:,1])+
                       (i*i*h[:,0,0]+2*i*j*h[:,0,1]+j*j*h[:,1,1])[:,None] for i,j in options])
    best = deltas.min(axis=0)
    return dict(improvable=int((best<0).sum()),optimum_ties=int(((deltas==best).sum(axis=0)>1).sum()),
                loss_gap_units=int(-best.sum()),negative=int((w[1]<0).sum()))


def models(c,w,baseline):
    n = c[:,0].sum(axis=0)
    constant = np.zeros((2,65),dtype=np.int64)
    constant[:,64] = np.rint(n*Q/(n.sum()+4)).astype(np.int64)
    role = constant.copy()
    role[:,0] = w[1,0]
    role[:,64] = w[0,0]
    running = np.vstack([w[1],w[0].sum(axis=0)]).T
    return dict(constant=constant,role=role,independent=split_sum(w,running),joint=np.array(baseline))


def split_sum(w,total):
    # A single CellHeadV1 bias must fit in [-8,8]. Use 16 groups of 4 bits.
    blocks = []
    for j in range(0,64,4):
        b = np.zeros_like(total)
        b[:,j:j+4] = w[1,j:j+4].T
        b[:,64] = w[0,j:j+4].sum(axis=0)
        blocks.append(b)
    require(np.array_equal(sum(blocks),total),"sum")
    return np.array(blocks)


def score(binary,x,y,w):
    parts = w.reshape(-1,2,65)
    logits = x@parts.sum(axis=0).T
    unique = np.unique(x,axis=0)
    combined = np.zeros((len(unique),2),dtype=np.int64)
    heads = []
    for i in range(0,len(parts),8):
        chunk = parts[i:i+8].reshape(-1,65)
        out = native(binary,dict(encoder=root("pair-v1"),rows=chunk.tolist(),
                                 features=(unique[:,:64]*Q).tolist()))
        heads.append(out["head"])
        require(np.array_equal(unique@chunk.T,out["logits"]),"Rust mismatch")
        combined += np.asarray(out["logits"]).reshape(len(unique),-1,2).sum(axis=1)
    require(np.array_equal(combined,unique@parts.sum(axis=0).T),"Rust sum")
    ok = logits[np.arange(len(y)),y]>logits[np.arange(len(y)),1-y]
    return dict(rust_vectors=len(unique),heads=heads,n=len(y),hit=int(ok.sum()),
                ties=int((logits[:,0]==logits[:,1]).sum()),counts=np.bincount(y).tolist(),
                per_class=np.bincount(y[ok],minlength=2).tolist())


def evaluate(chain,toolchain,compiler,archive,folder,binary):
    groups,full,x,y = blocks(archive)
    def timed(lib,digest,expected):
        return benchmark(x,y,groups["pooled"],lib,digest,expected)
    results,info,timing = run_native(chain,toolchain,compiler,groups,timed)
    for k,v in results.items():
        if k.startswith("removed_"):
            require(np.array_equal(v,results[k.replace("removed_","no_")]),"refit")
    reports = {k:diagnostics(groups[k],results[k]) for k in full}
    panels = {}
    for teacher in ("o4","gpt"):
        eps,_ = read_target(folder,teacher)
        views,label,_,_ = aligned(eps)
        panels[teacher] = {k:{name:score(binary,views["agent"],label,w)
                             for name,w in models(groups[k],results[k],v).items()} for k,v in full.items()}
    return dict(panels=panels,native=info,grid=reports,measurement=timing,
                deleted=[k[8:] for k in results if k.startswith("removed_")],source_rows=len(y))


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
