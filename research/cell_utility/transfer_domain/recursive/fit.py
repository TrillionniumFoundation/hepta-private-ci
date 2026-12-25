"""Affine soft anchors, exact-real action and task recursion, and independent restarts."""
import time

import numpy as np

from hia_online.speed import cg,chol
from hia_online.check import require
from prefix import Q

EYE = np.eye(65)
METHODS = ("row","block","direct","cg")
TAU = 1/16
TOL = 1e-10


def quant(w):
    require(np.isfinite(w).all() and abs(w).max()<=8,"head range")
    return np.rint(w*Q).astype(np.int64)


def initial(anchor,p0,tau=TAU):
    h = 4*EYE+tau*(anchor.T@anchor)
    parent = p0.astype(float)/Q
    return h,h@parent,parent


def recurse(inv,w,x,y):
    if not len(x):
        return inv,w
    z = inv@x.T
    k = chol(np.eye(len(x))+x@z,z.T).T
    return inv-k@z.T,w+k@(y-x@w)


def action(inv,w,x,y):
    for a,b in zip(x,y,strict=True):
        u = inv@a
        gain = u/(1+a@u)
        inv -= gain[:,None]*u
        w += gain[:,None]*(b-a@w)
    return inv,w


def sequence(method,anchor,p0,chunks,*,trace=False):
    require(method in METHODS,"unknown solver")
    h,b,w = initial(anchor,p0)
    inv = chol(h,EYE) if method in ("row","block") else None
    track,snap,iterations = [],[],0
    high = 0.
    for x,y in chunks:
        h += x.T@x
        b += x.T@y
        if method=="row":
            inv,w = action(inv,w,x,y)
        elif method=="block":
            inv,w = recurse(inv,w,x,y)
        elif method=="direct":
            w = chol(h,b)
        else:
            w,n = cg(lambda a:h@a-b,lambda a:h@a,w,1e-13*np.linalg.norm(b))
            iterations += n
        residual = float(np.linalg.norm(h@w-b)/np.linalg.norm(b))
        high = max(residual,high)
        require(residual<=TOL,"normal residual")
        snap.append(quant(w))
        if trace:
            track.append((w.copy(),float(np.linalg.norm(inv@h-EYE,ord=np.inf)) if inv is not None else 0.))
    return np.stack(snap),track,dict(worst_relative_residual=high,iterations=iterations),inv,w


def controls(anchor,p0,chunks):
    """Subspace and unconstrained reference paths, pre-quantization."""
    g = anchor.T@anchor
    spectrum,v = np.linalg.eigh(g)
    null = v[:,spectrum<1e-8]
    require(spectrum.min()>-1e-8 and (spectrum[spectrum>1e-8]>1e-5).all(),"ambiguous rank")
    rank = len(spectrum)-null.shape[1]
    require(rank==np.linalg.matrix_rank(anchor) and np.max(abs(anchor@null),initial=0.)<1e-8,"old span")
    h0,b0,w0 = initial(anchor,p0)
    h = np.zeros_like(h0)
    b = np.zeros_like(b0)
    names = ("source","fresh","parent","soft","unit","hard")
    out = {k:[np.zeros_like(p0) if k=="fresh" else p0] for k in names}
    old_v = anchor@p0
    moved = []
    for x,y in chunks:
        h += x.T@x
        b += x.T@y
        offset = null@chol(null.T@(h+4*EYE)@null,null.T@(b-h@w0)) if null.shape[1] else np.zeros_like(w0)
        require(abs(anchor@offset).max()<1e-9,"hard edit")
        for k,w in dict(source=w0,fresh=chol(h+4*EYE,b),parent=chol(h+4*EYE,b+4*w0),
                        soft=chol(h+h0,b+b0),unit=chol(h+4*EYE+g,b+(4*EYE+g)@w0),hard=w0+offset).items():
            out[k].append(quant(w))
        moved.append(int((anchor@out["hard"][-1]!=old_v).any(axis=1).sum()))
    return {k:np.stack(s) for k,s in out.items()},dict(rank=rank,free=null.shape[1],
             min_positive=float(spectrum[-rank]),rounded_old_changes=moved)


def drop(inv,w,chunks,indices):
    """Remove complete blocks one at a time. Each Schur complement must be positive definite."""
    require(len(set(indices))==len(indices) and all(0<=i<len(chunks) for i in indices),"invalid removal")
    for i in indices:
        x,y = chunks[i]
        if not len(x):
            continue
        z = inv@x.T
        k = chol(np.eye(len(x))-x@z,z.T).T
        inv = inv+k@z.T
        w = w-k@(y-x@w)
    return inv,w


def rebuild(anchor,p0,chunks,indices):
    h,b,_ = initial(anchor,p0)
    deleted = set(indices)
    for i,(x,y) in enumerate(chunks):
        if i not in deleted:
            h += x.T@x
            b += x.T@y
    return chol(h,EYE),chol(h,b),h,b


def compare(a,b,queries):
    r = (a!=b)
    distinct = np.unique(queries,axis=0)
    disagreement = 0
    for aa,bb in zip(a,b,strict=True):
        if np.array_equal(aa,bb):
            continue
        def decision(w):
            return np.sign(distinct@(w[:,1]-w[:,0]))
        disagreement += int((decision(aa)!=decision(bb)).sum())
    return dict(rounding=int(r.sum()),endpoints=int(r.any(axis=(1,2)).sum()),
                max_q24=int(abs(a-b).max()),decision_disagreement=disagreement,
                unique_queries=len(distinct))


def benchmark(anchor,p0,chunks,queries):
    checked,clocks = {},{k:[] for k in METHODS}
    ref,truth,*_ = sequence("direct",anchor,p0,chunks,trace=True)
    for kind in METHODS:
        states,record,diag,_,_ = sequence(kind,anchor,p0,chunks,trace=True)
        checked[kind] = dict(compare(states,ref,queries),**diag,
            max_float=float(max(abs(t[0]-s[0]).max() for t,s in zip(record,truth,strict=True))),
            inverse_error=max(s[1] for s in record))
    rng = np.random.default_rng(24122673)
    for _ in range(5):
        for method in rng.permutation(METHODS).tolist():
            start = time.perf_counter_ns()
            sequence(method,anchor,p0,chunks)
            clocks[method].append(time.perf_counter_ns()-start)
    active = [i for i,(x,_) in enumerate(chunks) if len(x)]
    _,_,_,inv,w = sequence("block",anchor,p0,chunks)
    removed = {}
    for ids in (active[:1],active[:8],list(range(len(chunks)))):
        times = {"recursive":[],"rebuild":[]}
        for _ in range(6):
            for method in rng.permutation(list(times)).tolist():
                start = time.perf_counter_ns()
                if method=="recursive":
                    a,m = drop(inv,w,chunks,ids)
                else:
                    b,u,h,rhs = rebuild(anchor,p0,chunks,ids)
                times[method].append(time.perf_counter_ns()-start)
        error = float(np.linalg.norm(h@m-rhs)/np.linalg.norm(rhs))
        stats = compare(quant(m)[None],quant(u)[None],queries)
        retry = error>TOL or stats["rounding"]!=0
        # The independent cold solve is authoritative. Never accept a discrepant removal.
        accepted = u if retry else m
        require(np.array_equal(quant(accepted),quant(u)),"mismatch")
        if len(ids)==len(chunks):
            require(np.array_equal(quant(accepted),p0),"parent not restored")
        removed[str(len(ids))] = dict(stats,rows=sum(len(chunks[i][0]) for i in ids),
            inverse_error=float(abs(a-b).max()),max_float=float(abs(m-u).max()),
            relative_residual=error,rebuild_required=retry,condition=float(np.linalg.cond(h)),
            time_ns={k:v[1:] for k,v in times.items()})
    return dict(methods=checked,removals=removed,time_ns=clocks,
                state_bytes=dict(inverse=inv.nbytes,head=w.nbytes,gram=inv.nbytes,rhs=w.nbytes,
                                 raw_chunks=sum(x.nbytes+y.nbytes for x,y in chunks)))
