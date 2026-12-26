"""Frozen lexical input comparison. No test split path is passed to this command."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

import numpy as np
from scipy.linalg import cho_factor,cho_solve
from scipy.optimize import minimize
from scipy.special import expit
from threadpoolctl import threadpool_info

from compact import RIDGE
from dialogue_data import load
from dialogue_fit import inputs,digest
from dialogue_model import select,wide_fit
from optimizers import adam_steps,loss_grad
from prefix import HERE,require

PCG = ("diagonal","global_mean","service_mean")
ARMS = (*PCG,"adam","bp","logistic60","logistic512")
CHECKS = (1,2,4,8,16,32,64,128,256)
LOCKS = ("LEXICAL_PLAN.md","lexical_fit.py","dialogue_data.py","dialogue_inputs.json",
         "dialogue_model.py","optimizers.py","dialogue_fit.py","compact.py")


def clock():
    return np.array([process_time_ns(),perf_counter_ns()],np.int64)


def preconditioner(x,source,method):
    require(method in PCG and x.dtype==np.float64 and x.shape[0]==len(source),"input")
    sums = np.asarray(x.sum(axis=0)).ravel()
    if method=="diagonal":
        return lambda r:r/(sums+RIDGE)
    if method=="global_mean":
        c = sums[:,None]/np.sqrt(len(source))
    else:
        groups,labels,counts = np.unique(source,return_inverse=True,return_counts=True)
        ids = labels.ravel()
        # Count sparse nonzeros by service and feature. Each training entry is one.
        c = np.zeros((x.shape[1],len(groups)))
        for j,n in enumerate(counts):
            c[:,j] = np.bincount(x[ids==j].indices,minlength=x.shape[1])/np.sqrt(n)
    d = sums-np.einsum("ij,ij->i",c,c)
    require(np.min(d)>-1e-6,"nonnegative group-centered variance")
    inv = 1/(RIDGE+np.maximum(d,0))
    u = inv[:,None]*c
    factor = cho_factor(np.eye(c.shape[1])+c.T@u,lower=True)
    def apply(r):
        return r*inv-u@cho_solve(factor,u.T@r,check_finite=False)
    return apply


def cg(x,y,source,method,checkpoints=CHECKS):
    apply = preconditioner(x,source,method)
    transpose = x.T
    r = transpose@y
    w = np.zeros_like(r)
    p = apply(r)
    rho = p@r
    for k in range(1,max(checkpoints)+1):
        v = x@p
        ap = transpose@v+RIDGE*p
        bot = p@ap
        require(rho>0 and bot>0 and np.isfinite(rho+bot),"positive quadratic form")
        a = rho/bot
        w += a*p
        r -= a*ap
        if k in checkpoints:
            yield k,[w]
        z = apply(r)
        next_rho = r@z
        p = z+(next_rho/rho)*p
        rho = next_rho


def iterative(x,y,source,method):
    if method in PCG:
        yield from cg(x,y,source,method)
        return
    w = np.zeros((x.shape[1],1))
    if method=="bp":
        p = [w,np.random.default_rng(528).normal(0,1/8,(x.shape[1],16)),np.zeros((16,1))]
        grad = lambda p:loss_grad(x,y[:,None],p)[1]
    else:
        require(method=="adam","optimizer")
        p = [w]
        grad = lambda p:[x.T@(x@p[0]-y[:,None])+RIDGE*p[0]]
    for k,params in adam_steps(p,grad):
        if k:
            yield k,params


def predict(method,x,p):
    s = x@p[0]
    if method=="bp":
        s += np.maximum(x@p[1],0)@p[2]
    require(s.size==x.shape[0] and np.isfinite(s).all(),"score")
    return expit(s.ravel()) if method.startswith("logistic") else s.ravel()


def logistic(x,y,method):
    if method=="logistic60":
        return wide_fit(x,y)
    require(method=="logistic512","logistic")
    def objective(w):
        s = x@w
        return (np.logaddexp(0,s).sum()-s@y+RIDGE/2*(w@w),x.T@(expit(s)-y)+RIDGE*w)
    z = minimize(objective,np.zeros(x.shape[1]),method="L-BFGS-B",jac=True,options={"maxiter":512})
    require(z.success or z.nit==512,"logistic solve")
    return [z.x],dict(steps=int(z.nit),evaluations=int(z.nfev),converged=bool(z.success),
                      objective=float(z.fun),max_gradient=float(np.abs(z.jac).max()))


def check_objective(x,y,p):
    w = p[0]
    e = x@w-y
    r = x.T@e+RIDGE*w
    loss = float((e@e+RIDGE*(w@w))/2)
    gap = float((r@r)/(2*RIDGE))
    return dict(loss=loss,absolute=gap,relative=gap/(loss-gap) if gap<loss else None)


def fit(name,tx,ty,source,dx,dy):
    train = np.zeros(2,np.int64)
    valid = train.copy()
    separate = train.copy()
    history,timing,parameters = [],[],{}
    meta = {}
    selected = None
    start = clock()
    if name.startswith("logistic"):
        params,meta = logistic(tx,ty,name)
        series = [(meta["steps"],params)]
    else:
        series = iterative(tx,ty,source,name)
    for step,p in series:
        now = clock()
        train += now-start
        dev = select(dy,predict(name,dx,p))
        diagnostic = name in PCG and step==256
        if not diagnostic and (selected is None or dev["numerator"]>selected["numerator"]):
            selected = dict(dev,step=step)
            parameters["picked"] = [a.copy() for a in p]
        valid += clock()-now
        begin = clock()
        item = dict(dev,step=step,diagnostic=diagnostic)
        if name in PCG:
            item["objective"] = check_objective(tx,ty,p)
        if diagnostic:
            parameters["diagnostic"] = [a.copy() for a in p]
        item["digest"] = digest(p)
        history.append(item)
        separate += clock()-begin
        timing.append(dict(step=step,train=train.tolist(),valid=valid.tolist(),extra=separate.tolist()))
        start = clock()
    require(selected is not None and all(t["denominator"]==selected["denominator"] for t in history),"selection")
    return dict(logistic=meta,chosen=selected,trace=history,
                parameters={k:digest(p) for k,p in parameters.items()}),parameters,timing


def main(folder,run,reverse):
    require(all(t["num_threads"]==1 for t in threadpool_info()),"single thread")
    start = clock()
    spec = inputs()
    tr,dv = [load(folder,s,spec[s]) for s in ("train","dev")]
    tx,dx = tr.wide.astype(float),dv.wide.astype(float)
    ty,dy = tr.y.astype(float),dv.y.astype(float)
    require(tx.shape==(164982,32769) and tx.has_canonical_format and np.all(tx.data==1),"train")
    require(dx.shape==(24363,32769) and dx.has_canonical_format and np.all(dx.data==1),"dev")
    order = ARMS[::-1] if reverse else ARMS
    result = dict(ns=dict(order=order,input=(clock()-start).tolist(),methods={}),
                  methods={},code={k:sha256((HERE/k).read_bytes()).hexdigest() for k in LOCKS})
    store = {}
    for name in order:
        info,params,time = fit(name,tx,ty,tr.source,dx,dy)
        result["ns"]["methods"][name] = time
        result["methods"][name] = info
        for key,p in params.items():
            for j,a in enumerate(p):
                store[f"{name}_{key}_{j}"] = a
        print(name,info["chosen"]["step"],time[-1]["train"],file=sys.stderr,flush=True)
    np.savez(run,**store)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),bool(int(sys.argv[3])))
