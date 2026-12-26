"""Compare identical anchored least-squares checkpoints. No test targets for timing."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns, process_time_ns

import numpy as np

import bridge as br
from episode_solve import cg, solve_cg, factor, rank, maximum, TOL
from grow_trial import dump
from probe_build import studies
from teachers import HERE, require

LOCK = "c991210b4ce4bcabeca0023290034392f5b46bb91d643245abe2372520110113"
METHODS = ("full_bp","moment_cg","factor","inverse")
PASSES = 4


def bp(z,x,y,w0,start):
    # Half squared error through one scalar affine head. The old targets are its frozen outputs.
    alpha = br.ALPHAS["soft"]
    def regular(r):
        return 4*r+alpha*(z.T@(z@r))
    def gradient(v):
        return x.T@(x@v-y)+regular(v-w0)
    def hessian(v):
        return x.T@(x@v)+regular(v)
    return cg(start,gradient,hessian)


def clock(fn):
    wall = perf_counter_ns()
    cpu = process_time_ns()
    w,steps = fn()
    work = process_time_ns()-cpu
    elapsed = perf_counter_ns()-wall
    return w,steps,elapsed,work


def singles(z,x,y,w0,a0):
    obs, timings = {}, []
    for n in (8,128,len(y)):
        # All four methods start with information available at the end of the previous eight-row batch.
        prev = (n-1)//8*8
        p,q = x[:n],y[:n,None]
        u,v = p[prev:],q[prev:]
        aa = a0+p[:prev].T@p[:prev]
        bb = a0@w0+p[:prev].T@q[:prev]
        start = factor(aa,bb)
        inv = factor(aa,np.eye(len(aa)))
        a,b = aa+u.T@u,bb+u.T@v
        target = factor(a,b)
        g = p.T@(p@start-q)+4*(start-w0)+br.ALPHAS["soft"]*z.T@(z@(start-w0))
        mismatch = maximum(g-(a@start-b))
        require(mismatch <= 1.e-7,"gradient")
        jobs = {"full_bp":lambda:bp(z,p,q,w0,start),
                "moment_cg":lambda:solve_cg(a,b,start),
                "factor":lambda:(factor(a,b),1),
                "inverse":lambda:(rank(u,v,inv,start)[1],1)}
        warm = {m:f() for m,f in jobs.items()}
        record = {}
        for m,(w,steps) in warm.items():
            residual = maximum(a@w-b)
            require(residual<=TOL, "solver residual")
            record[m]=dict(steps=steps,residual=residual,error=maximum(w-target),
                           diff=int(np.count_nonzero(br.quantize(w)!=br.quantize(target))))
        obs[str(n)] = dict(gradient=mismatch,methods=record)
        elapsed = {m:[] for m in METHODS}
        for k in range(PASSES):
            for m in METHODS[k:]+METHODS[:k]:
                w,steps,wall,cpu = clock(jobs[m])
                require(steps==warm[m][1] and np.array_equal(w,warm[m][0]),"changed solution")
                elapsed[m].append([wall,cpu])
        timings.append(elapsed)
    return obs,timings


def trajectory(a0,w0,x,y,method):
    require(method in ("factor","inverse"),"path")
    a,b = a0.copy(),a0@w0
    w = w0.copy()
    if method=="inverse":
        p = factor(a,np.eye(len(w)))
    out = []
    for i in range(0,len(y),8):
        u,v = x[i:i+8],y[i:i+8]
        a += u.T@u
        b += u.T@v
        if method=="factor":
            w = factor(a,b)
        else:
            p,w = rank(u,v,p,w)
        require(maximum(a@w-b)<=TOL,"stream residual")
        out.append(br.quantize(w).astype("<i8").tobytes())
    return sha256(b"".join(out)).hexdigest(), len(out)


def run(tau,tele,report,out):
    raw = (HERE/"bridge_lock.json").read_bytes()
    require(sha256(raw).hexdigest()==LOCK,"lock")
    origin = json.loads(raw)
    for name,h in origin["files"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==h,"version")
    train = br.panels(studies(tau,tele),0)
    cases = {}
    totals = np.zeros((3,len(METHODS),PASSES,2),np.int64)
    cumulative = np.zeros((2,PASSES,2),np.int64)
    path = ("factor","inverse")
    for name,ref in origin["training"].items():
        key,h,i = name.rsplit("_",2)
        z,t,x,y,_,digest = br.prep(train,key,int(h),int(i))
        require(digest==ref["training"],"training identity")
        g = z.T@z
        a0 = 4*np.eye(br.D)+br.ALPHAS["soft"]*g
        w0 = factor(g+4*np.eye(br.D),z.T@t)
        measurements,times = singles(z,x,y,w0[:,None],a0)
        cases[name] = measurements
        for j,row in enumerate(times):
            for pos,m in enumerate(METHODS):
                totals[j,pos] += np.array(row[m])
        receipt = ref["results"]["soft"]
        expected = (receipt["digest"],receipt["batches"])
        for m in path:
            require(trajectory(a0,w0,x,y,m)==expected,"warm path")
        for k in range(PASSES):
            for m in (path if k%2==0 else path[::-1]):
                w,n,wall,cpu = clock(lambda: trajectory(a0,w0,x,y,m))
                require((w,n)==expected,"stream alignment")
                cumulative[path.index(m),k]+=[wall,cpu]
    def results(a,labels):
        return {name:row.tolist() for name,row in zip(labels,a,strict=True)}
    data = {k:results(row,METHODS) for k,row in zip(("8","128","all"),totals,strict=True)}
    with report.open("xb") as f:
        f.write(dump(dict(lock=LOCK,observations=cases)))
    with out.open("xb") as f:
        f.write(dump(dict(ns=["elapsed","cpu"],checkpoints=data,trajectory=results(cumulative,path))))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
