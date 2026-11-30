"""Capacity-matched gradient baselines and degree-two/Gaussian kernel controls.

See CAPACITY_PROTOCOL.md. Single-CPU-thread time covers the edit, from parent.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy.linalg import solve
from scipy.optimize import minimize

from cpu_replay import EYE, SEEDS, bias, channels, mnist, optical, ridge
from quadratic import usps


def gradient_run(inputs,targets,bank,w0,family):
    width=bank.shape[1]
    def objective(theta):
        b=theta[:bank.size].reshape(bank.shape)
        w=theta[bank.size:].reshape(w0.shape)
        h,dl,dr=channels(inputs,b,family,True)
        err=h@w-targets
        db,dw=b-bank,w-w0
        loss=.5*((err*err).sum()+.5*((db*db).sum()+(dw*dw).sum()))
        gw=h.T@err+.5*dw
        gh=err@w[:-1].T
        gb=inputs.T@(gh[:,:width]*dl+gh[:,width:]*dr)+.5*db
        return loss,np.r_[gb.ravel(),gw.ravel()]
    start=time.perf_counter_ns()
    captured={}
    count=0
    def observe(theta):
        nonlocal count
        count+=1
        if count in (200,800):
            captured[count]=(theta.copy(),(time.perf_counter_ns()-start)/1e6)
    result=minimize(objective,np.r_[bank.ravel(),w0.ravel()],jac=True,method="L-BFGS-B",callback=observe,
                    options={"ftol":1e-11,"gtol":1e-6,"maxiter":800,"maxcor":10})
    elapsed=(time.perf_counter_ns()-start)/1e6
    for stop in (200,800):
        if stop not in captured:
            captured[stop]=(result.x.copy(),elapsed)
    out={}
    for stop,(theta,ms) in captured.items():
        b=theta[:bank.size].reshape(bank.shape)
        w=theta[bank.size:].reshape(w0.shape)
        obj,der=objective(theta)
        out[stop]=(b,w,ms,dict(objective=float(obj),grad_norm=float(np.linalg.norm(der)),
                               actual_iters=min(count,stop),converged=bool(result.success and count<=stop)))
    return out


def gram(x,y,kind):
    prod=x@y.T
    if kind=="poly2":
        return (1+prod/x.shape[1])**2
    dist=np.sum(x*x,1)[:,None]-2*prod+np.sum(y*y,1)
    return np.exp(-np.maximum(dist,0)/(2*x.shape[1]))


def trial(tr,te,seed,rev):
    x,y=tr;xt,yt=te
    old=np.arange(5)+(5 if rev else 0)
    new=np.setdiff1d(np.arange(10),old)
    rng=np.random.default_rng(seed)
    ids=np.arange(len(y))
    def sample(labels,n,avail):
        return np.concatenate([rng.choice(avail[y[avail]==k],min(n,np.sum(y[avail]==k)),False) for k in labels])
    base=sample(old,400,ids)
    inc,anc=sample(new,16,ids),sample(old,8,base)
    mu=x[base].mean(0)
    scale=np.sqrt(((x[base]-mu)**2).mean())
    norm=lambda a:bias((a-mu)/scale)
    tt=norm(xt)
    mask=np.isin(yt,old)
    rngstate=rng.bit_generator.state
    def bank_for(width):
        r=np.random.default_rng()
        r.bit_generator.state=rngstate
        return r.normal(size=(65,width))/8
    def score(log):
        ok=log.argmax(1)==yt
        return dict(old=float(ok[mask].mean()),new=float(ok[~mask].mean()))
    rows={}
    for w,family in [(92,"prices"),(120,"prices"),(92,"relu"),(120,"relu")]:
        b=bank_for(w)
        h=channels(norm(x[base]),b,family)
        w0=ridge(h,EYE[y[base]])
        start=time.perf_counter_ns()
        xa=norm(x[anc])
        inputs=np.vstack((norm(x[inc]),xa))
        target=np.vstack((EYE[y[inc]],channels(xa,b,family)@w0))
        gather=(time.perf_counter_ns()-start)/1e6
        fits=gradient_run(inputs,target,b,w0,family)
        for n,(bn,wn,ms,meta) in fits.items():
            log=np.concatenate([channels(c,bn,family)@wn for c in np.array_split(tt,max(1,len(tt)//500))])
            rows[f"{family}{w}_bp{n}"]={**score(log),**meta,"fit_ms":gather+ms,"params":bn.size+wn.size}
    b=bank_for(64)
    w0=ridge(channels(norm(x[base]),b,"prices"),EYE[y[base]])
    for kernel in ("poly2","rbf"):
        start=time.perf_counter_ns()
        xa=norm(x[anc])
        inputs=np.vstack((norm(x[inc]),xa))[:,:-1]
        target=np.vstack((EYE[y[inc]],channels(xa,b,"prices")@w0))
        cov=gram(inputs,inputs,kernel)
        cov.flat[::len(cov)+1]+=.5
        weights=solve(cov,target,assume_a="pos")
        ms=(time.perf_counter_ns()-start)/1e6
        rows[kernel]={**score(gram(tt[:,:-1],inputs,kernel)@weights),"fit_ms":ms}
    return {"seed":seed,"reverse":rev,"methods":rows}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("data",choices=["mnist","optdigits","usps"])
    args=parser.parse_args()
    tr,te={"mnist":mnist,"optdigits":optical,"usps":usps}[args.data]()
    rows=[]
    for seed in SEEDS:
        for rev in (0,1):
            rows.append(trial(tr,te,seed,rev))
        Path("capacity_"+args.data+".json").write_text(json.dumps(rows,allow_nan=False,separators=(",",":"))+"\n")
        print(args.data,seed,len(rows),flush=True)


if __name__=="__main__":
    main()
