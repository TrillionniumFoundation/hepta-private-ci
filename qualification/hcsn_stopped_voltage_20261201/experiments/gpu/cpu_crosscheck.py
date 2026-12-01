"""Independent NumPy/SciPy pooled MLE and direct estimator for the GPU design."""
import json
from pathlib import Path
import time
import numpy as np
from scipy.optimize import minimize
from scipy.special import log_ndtr
from threadpoolctl import threadpool_limits


def generate(rng,n,m):
    z=rng.uniform(-1,1,size=(n,5))
    x=np.column_stack((np.ones(n),z,z[:,1]*z[:,2],z[:,0]*z[:,4]))
    u=np.exp(x @ [-.10,.34,-.25,.17,.05,-.12,.14,.11])[:,None]
    v=np.exp(x @ [-.3,-.2,.29,-.11,.13,.22,-.09,.06])[:,None]
    hit=rng.wald(u/v,u**2,size=(n,m))
    censor=rng.exponential(1/.6,(n,m))
    return x,np.minimum(hit,censor),hit<=censor


def likelihood(w,dataset):
    x,t,seen=dataset
    u,v=np.exp(x @ w.reshape(-1,2)).T[:, :, None]
    root=np.sqrt(t)
    a=(u-v*t)/root
    log_weight=2*u*v+log_ndtr(-(u+v*t)/root)
    log_hi=log_ndtr(a)
    log_s=log_hi+np.log(-np.expm1(np.minimum(log_weight-log_hi,-1e-15)))
    log_f=np.log(u)-.5*np.log(2*np.pi)-1.5*np.log(t)-.5*a**2
    # e^(2uv) phi(-(u+vt)/sqrt(t))=phi((u-vt)/sqrt(t)) cancels terms.
    dv_s=-2*u*v*np.exp(log_weight-log_s)
    du_s=2*u/root*np.exp(-.5*a**2-.5*np.log(2*np.pi)-log_s)+dv_s
    du=np.where(seen,1-u*(u-v*t)/t,du_s)
    dv=np.where(seen,v*(u-v*t),dv_s)
    gradient=-(x.T @ np.column_stack((du.sum(axis=1),dv.sum(axis=1))))/t.size
    return -np.where(seen,log_f,log_s).mean(),gradient.ravel()


def direct(dataset):
    x,t,seen=dataset
    counts=seen.sum(axis=1)
    mean=(t*seen).sum(axis=1)/counts
    u=((seen/t).sum(axis=1)/counts-1/mean)**-.5
    v=u/mean+np.log((counts+.5)/(seen.shape[1]+1))/u
    target=np.log(np.column_stack((u,np.maximum(v,.03))))
    return np.linalg.solve(x.T @ (x*counts[:,None])+1e-8*np.eye(x.shape[1]),x.T @ (target*counts[:,None]))


def main():
    rows=[]
    for seed in (98311,121403,203177,300043):
        for repeats in [64,256]:
            source,target,_=np.random.SeedSequence([seed,repeats]).spawn(3)
            train=generate(np.random.default_rng(source),256,repeats)
            test=generate(np.random.default_rng(target),512,96)
            started=time.perf_counter()
            weights=direct(train)
            direct_s=time.perf_counter()-started
            started=time.perf_counter()
            opt=minimize(likelihood,np.zeros(16),args=(train,),jac=True,method="L-BFGS-B",
                         options={"ftol":1e-12,"gtol":1e-7,"maxiter":100})
            pooled_s=time.perf_counter()-started
            assert opt.success
            direct_nll=float(likelihood(weights.ravel(),test)[0])
            pooled_nll=float(likelihood(opt.x,test)[0])
            rows.append(dict(seed=seed,repeats=repeats,direct_nll=direct_nll,pooled_nll=pooled_nll,
                             direct_fit_s=direct_s,pooled_fit_s=pooled_s,pooled_calls=int(opt.nfev),
                             direct_weights=weights.tolist(),pooled_weights=opt.x.reshape(-1,2).tolist()))
    Path(__file__).with_name("cpu_crosscheck.json").write_text(json.dumps(rows,indent=2)+"\n")
    for repeats in [64,256]:
        selected=[r for r in rows if r["repeats"]==repeats]
        print(repeats,[round(r["direct_nll"]-r["pooled_nll"],7) for r in selected],
              [round(np.mean([r[k] for r in selected]),6) for k in
               ["direct_nll","pooled_nll","direct_fit_s","pooled_fit_s"]])


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
