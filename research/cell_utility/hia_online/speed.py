"""Same 65-dimensional prediction problem, with cost accounting from int64 binary rows."""
import json
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from threadpoolctl import threadpool_info, threadpool_limits

from prefix import Q
from transfer_domain.score import read_target
from transfer_domain.visibility import aligned
from .check import HERE,require
from .study_joint import moments,linear,reference
from .study_pair import blocks,score

KIND = ("integer","blas","bitmap","hybrid","cg_gram","cg_rows")
EYE = np.eye(65)


def dense(x,y):
    u,v = x.astype(float),y.astype(float)
    return np.c_[u.T@u,u.T@v]


def bits(x,y):
    packed = np.packbits(np.c_[x,y].T,axis=1)
    masks = [int.from_bytes(row,"little") for row in packed]
    return np.array([[(a&b).bit_count() for b in masks] for a in masks[:65]],dtype=np.int64)


def count(k,x,y):
    if k=="integer":
        return moments(x,y)
    if k=="bitmap":
        return bits(x,y)
    return dense(x,y)


def chol(a,b):
    return cho_solve(cho_factor(a,check_finite=False),b,check_finite=False)


def refresh(x,y,h,b,inv,w):
    """Choose the smaller solve. Large blocks start again at accumulated statistics."""
    if len(x)>=len(h) or inv is None:
        pinv = chol(h,EYE)
        return pinv@b,pinv
    z = inv@x.T
    gain = chol(np.eye(len(x))+x@z,z.T).T
    return w+gain@(y-x@w), inv-gain@z.T


def cg(gradient,product,w,tol):
    """Frobenius CG on a pair of output columns. Restart each block from the last solution."""
    w = w.copy()
    r = -gradient(w)
    p = r.copy()
    loss = np.vdot(r,r)
    for steps in range(257):
        if loss<=tol**2 or steps==256:
            return w,steps
        hp = product(p)
        step = loss/np.vdot(p,hp)
        w += step*p
        r -= step*hp
        new = np.vdot(r,r)
        p = r+(new/loss)*p
        loss = new


def update(kind,x,y,ends):
    out = []
    start = 0
    stat = np.zeros((65,67),dtype=np.int64 if kind in ("bitmap","integer") else float)
    w = np.zeros((65,2))
    inv = None
    if kind=="cg_rows":
        xf,yf = x.astype(float),y.astype(float)
    for end in ends:
        n = 0
        if kind=="cg_rows":
            u,v = xf[:end],yf[:end]
            # Forward prediction and reverse differentiation of the full row loss.
            def gradient(a):
                return u.T@(u@a-v)+4*a
            def product(a):
                return u.T@(u@a)+4*a
            w,n = cg(gradient,product,w,1e-13*np.linalg.norm(u.T@v))
        else:
            a,b = x[start:end],y[start:end]
            stat += count(kind,a,b)
            h,rhs = stat[:,:65]+4*EYE,stat[:,65:].astype(float,copy=False)
            if kind=="cg_gram":
                w,n = cg(lambda a:h@a-rhs,lambda a:h@a,w,1e-13*np.linalg.norm(rhs))
            elif kind=="hybrid":
                w,inv = refresh(a,b,h,rhs,inv,w)
            else:
                w = chol(h,rhs)
        out.append((w,np.rint(w*Q).astype(np.int64),n))
        start = end
    return out


def compare(values,prefix):
    detail = []
    for (w,q,n),t in zip(values,prefix,strict=True):
        h,b = linear(t)
        ref = np.linalg.solve(h,b)
        r = np.linalg.norm(h@w-b)/np.linalg.norm(b)
        delta = np.abs(q-reference(t))
        detail.append(dict(steps=n,relative=float(r),largest=float(np.abs(w-ref).max()),
                           q24=int(delta.max()),different=int(np.count_nonzero(delta))))
    return dict(steps=sum(d["steps"] for d in detail),cap=sum(d["steps"]==256 for d in detail),
                peak_relative=max(d["relative"] for d in detail),error=max(d["largest"] for d in detail),
                unmatched=sum(d["different"] for d in detail),worst_q24=max(d["q24"] for d in detail),
                final=detail[-1],steps_by_prefix=[d["steps"] for d in detail])


def study(x,y,ends,repeats=6):
    tables,start = [],0
    t = np.zeros((65,67),dtype=np.int64)
    for end in ends:
        part = moments(x[start:end],y[start:end])
        for f in (dense,bits):
            require(np.array_equal(f(x[start:end],y[start:end]),part),"binary counter mismatch")
        t = t+part
        tables.append(t)
        start = end
    require(np.array_equal(t,moments(x,y)),"prefix sum")
    scores,final,elapsed = {},{},{k:[] for k in KIND}
    for k in KIND:
        warm = update(k,x,y,ends)
        scores[k] = compare(warm,tables)
        final[k] = warm[-1][1].T
    for i in range(repeats):
        for k in (KIND if i%2==0 else reversed(KIND)):
            tick = time.perf_counter_ns()
            actual = update(k,x,y,ends)
            elapsed[k].append(time.perf_counter_ns()-tick)
            require(compare(actual,tables)==scores[k],"repeat mismatch")
    for k in KIND:
        scores[k].update(times_ns=elapsed[k],median_ns=median(elapsed[k]))
    return scores,final


def run(archive,folder,binary):
    _,frozen,x,y = blocks(archive)
    require(set(np.unique(x))=={0,1} and set(np.unique(y))=={0,1},"not binary")
    ends = list(range(512,len(x),512))+[len(x)]
    with threadpool_limits(limits=1):
        limits = [[a["internal_api"],a["num_threads"]] for a in threadpool_info()]
        require(limits and all(n==1 for _,n in limits),"threads")
        cold,one = study(x,y,[len(x)])
        stream,many = study(x,y,ends)
    require(np.array_equal(one["blas"],frozen["pooled"]),"parent")
    panels = {}
    for teacher in ("o4","gpt"):
        views,target,_,_ = aligned(read_target(folder,teacher)[0])
        x = views["agent"]
        ref = x@one["blas"].T
        panels[teacher] = {}
        for phase,models in (("cold",one),("stream",many)):
            by_arm = {}
            for key,w in models.items():
                a = x@w.T
                by_arm[key] = dict(flips=int((np.sign(a[:,0]-a[:,1])!=np.sign(ref[:,0]-ref[:,1])).sum()),
                                   **score(binary,x,target,w))
            panels[teacher][phase] = by_arm
    return dict(panels=panels,threads=limits,ends=ends,cold=cold,stream=stream)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
