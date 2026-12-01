"""Audit the effect of repeated observations, with a fixed total label budget."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.optimize import minimize
from scipy.special import log_ndtr
from threadpoolctl import threadpool_limits
from cpu_crosscheck import generate, likelihood


def direct(train):
    x,t,observed=train
    n=observed.sum(axis=1)
    included=n>=3
    x,t,observed,n=x[included],t[included],observed[included],n[included]
    mt=(observed*t).sum(axis=1)/n
    u=((observed/t).sum(axis=1)/n-1/mt)**(-0.5)
    v=u/mt+np.log((n+0.5)/(t.shape[1]+1))/u
    target=np.log(np.column_stack([u,np.maximum(v,0.03)]))
    gram=x.T @ (x*n[:,None])
    fit=np.linalg.solve(gram+1e-8*np.eye(x.shape[1]),x.T @ (target*n[:,None]))
    return fit,int((~included).sum()),int((v<0.03).sum())


def score_step(w,train):
    x,t,observed=train
    u,v=np.exp(x @ w).T[:,:,None]
    sqrt_t=np.sqrt(t)
    a=(u-v*t)/sqrt_t
    log_a=log_ndtr(a)
    log_b=2*u*v+log_ndtr(-(u+v*t)/sqrt_t)
    log_s=log_a+np.log(-np.expm1(np.minimum(log_b-log_a,-1e-15)))
    score_v=-2*u*v*np.exp(log_b-log_s)
    score_u=2*u/sqrt_t*np.exp(-.5*a**2-.5*np.log(2*np.pi)-log_s)+score_v
    du=np.where(observed,1-u*(u-v*t)/t,score_u)
    dv=np.where(observed,v*(u-v*t),score_v)
    total=x.T @ np.column_stack([du.sum(axis=1),dv.sum(axis=1)])
    width=2*x.shape[1]
    fisher=np.zeros((width,width))
    for j,sj in enumerate([du,dv]):
        for k,sk in enumerate([du,dv]):
            fisher[j::2,k::2]=x.T @ (x*(sj*sk).sum(axis=1)[:,None])
    update=np.linalg.solve(fisher+1e-8*np.eye(width),total.ravel())
    return w+update.reshape(w.shape)


def main():
    rows=[]
    for seed in [33149,61559,61909,98791]:
        held=generate(np.random.default_rng(np.random.SeedSequence([seed,13])),512,96)
        for repeats in [16,64,256,1024]:
            keys=65536//repeats
            train=generate(np.random.default_rng(np.random.SeedSequence([seed,repeats,17])),keys,repeats)
            start=perf_counter()
            w,missing,clipped=direct(train)
            t0=perf_counter()-start
            start=perf_counter()
            w1=score_step(w,train)
            t1=perf_counter()-start
            start=perf_counter()
            best=minimize(likelihood,np.zeros(16),args=(train,),method="L-BFGS-B",jac=True,
                          options={"maxiter":150,"ftol":1e-12,"gtol":1e-7})
            t2=perf_counter()-start
            assert best.success
            scores=[float(likelihood(a.ravel(),held)[0]) for a in [w,w1,best.x]]
            rows.append(dict(seed=seed,training_keys=keys,repeats=repeats,usable_keys=keys-missing,
                             floored_keys=clipped,direct_nll=scores[0],one_step_nll=scores[1],pool_nll=scores[2],
                             direct_s=t0,one_score_including_direct_s=t0+t1,pool_s=t2))
    output=Path(__file__).with_name("fixed_budget_results.json")
    output.write_text(json.dumps(rows,indent=2)+"\n")
    for repeats in [16,64,256,1024]:
        sel=[r for r in rows if r["repeats"]==repeats]
        print(repeats,[(k,str(round(np.mean([r[k]-r["pool_nll"] for r in sel]),6)),
                         sum(r[k] <= r["pool_nll"]+.001 for r in sel)) for k in ["direct_nll","one_step_nll"]])


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
