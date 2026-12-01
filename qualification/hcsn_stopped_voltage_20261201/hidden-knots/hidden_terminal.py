"""Unknown hidden ReLU biases from firing-time labels. Python 3, NumPy, SciPy."""
from dataclasses import dataclass
import json
from pathlib import Path
import platform
from time import perf_counter
import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import log_ndtr
from threadpoolctl import threadpool_limits


SEEDS = (77551,81869,92333,106963)
BOUNDS = ((-.65,-.12),(.12,.65))
STARTS = ((-.55,.55),(-.38,.38),(-.22,.22))
TRUE_W = np.array([[-.12,-.20],[.27,.18],[1.12,-.93],[-1.42,1.37]])
X_TRAIN = np.linspace(-1.,1.,65)


@dataclass
class Sample:
    x: np.ndarray
    t: np.ndarray
    seen: np.ndarray


def features(x,knots):
    return np.column_stack([np.ones(len(x)),x,*[np.maximum(x-k,0) for k in knots]])


def generate(seed,repeats):
    true_rng=np.random.default_rng(np.random.SeedSequence([seed,1]))
    knots=np.array([true_rng.uniform(-.59,-.17),true_rng.uniform(.17,.59)])
    def sample(rng,x,n):
        u,v=np.exp(features(x,knots) @ TRUE_W).T[:,:,None]
        hit=rng.wald(u/v,u**2,size=(len(x),n))
        censor=rng.exponential(1/.6,size=hit.shape)
        return Sample(x,np.minimum(hit,censor),hit<=censor)
    train=sample(np.random.default_rng(np.random.SeedSequence([seed,2,repeats])),X_TRAIN,repeats)
    held_rng=np.random.default_rng(np.random.SeedSequence([seed,3]))
    held=sample(held_rng,held_rng.uniform(-1,1,256),128)
    return train,held,knots


def log_terms(field,t,seen):
    """Conditional log likelihood and local reverse derivatives in two log fields."""
    u,v=np.exp(field).T[:,:,None]
    root=np.sqrt(t)
    a=(u-v*t)/root
    A=log_ndtr(a)
    B=2*u*v+log_ndtr(-(u+v*t)/root)
    ls=A+np.log(-np.expm1(np.minimum(B-A,-1e-15)))
    lf=np.log(u)-.5*np.log(2*np.pi)-1.5*np.log(t)-.5*a*a
    dv=-2*u*v*np.exp(B-ls)
    du=2*u/root*np.exp(-.5*a*a-.5*np.log(2*np.pi)-ls)+dv
    du=np.where(seen,1-u*(u-v*t)/t,du)
    dv=np.where(seen,v*(u-v*t),dv)
    divisor=t.size
    local=np.column_stack([-du.sum(axis=1),-dv.sum(axis=1)])/divisor
    return float(-np.where(seen,lf,ls).mean()),local


def objective(theta,train):
    knots=theta[:2]
    w=theta[2:].reshape(4,2)
    h=features(train.x,knots)
    loss,delta=log_terms(h @ w,train.t,train.seen)
    # Reverse propagation into both hidden biases, using d ReLU(x-k)/dk.
    grad_k=-((train.x[:,None]>knots)*(delta @ w[2:].T)).sum(axis=0)
    return loss,np.r_[grad_k,(h.T @ delta).ravel()]


def fit_bp(train):
    trials=[]
    for init in STARTS:
        start=perf_counter()
        ans=minimize(objective,np.r_[init,np.zeros(8)],args=(train,),jac=True,method="L-BFGS-B",
                     bounds=[*BOUNDS,*[(-4,4)]*8],options={"ftol":1e-12,"gtol":1e-7,"maxiter":150,"maxls":40})
        trials.append(dict(theta=ans.x.tolist(),objective=float(ans.fun),success=bool(ans.success),
                           diagnostic=str(ans.message),objective_calls=int(ans.nfev),seconds=perf_counter()-start))
    return trials


def empirical_targets(sample):
    e,t=sample.seen,sample.t
    n=e.sum(axis=1)
    keep=n>=3
    e,t,n=e[keep],t[keep],n[keep]
    mt=(e*t).sum(axis=1)/n
    distance=((e/t).sum(axis=1)/n-1/mt)**-.5
    speed=distance/mt+np.log((n+.5)/(t.shape[1]+1))/distance
    target=np.log(np.column_stack([distance,np.maximum(speed,.03)]))
    return sample.x[keep],target,n,int((~keep).sum()),int((speed<.03).sum())


def line_intersections(x,target,weights,initial):
    """Find the two knots by least squares intersections of adjacent affine maps."""
    regime=np.searchsorted(initial,x)
    lines=[]
    for idx in range(3):
        pick=regime==idx
        grid=features(x[pick],[])
        weight=weights[pick]**.5
        lines.append(np.linalg.lstsq(grid*weight[:,None],target[pick]*weight[:,None],rcond=None)[0])
    points=[]
    for j,(lo,hi) in enumerate(BOUNDS):
        d=lines[j+1]-lines[j]
        norm=d[1] @ d[1]
        if norm<=1e-12:
            return initial
        points.append(np.clip(-(d[0] @ d[1])/norm,lo,hi))
    return np.array(points)


def fit_affine(x,y,n,k):
    h=features(x,k)
    w=np.linalg.solve(h.T @ (n[:,None]*h), h.T @ (n[:,None]*y))
    residual=float(np.sum(n[:,None]*(h @ w-y)**2))
    return residual,w


def fit_hidden_direct(x,y,n):
    """Finite globally searched grid, plus one continuous intersection candidate."""
    best=None
    for left in np.linspace(*BOUNDS[0],23):
        for right in np.linspace(*BOUNDS[1],23):
            k=np.array([left,right]); loss,w=fit_affine(x,y,n,k)
            if best is None or loss<best[0]:
                best=(loss,k,w)
    continuous=line_intersections(x,y,n,best[1])
    loss,w=fit_affine(x,y,n,continuous)
    if loss<best[0]:
        return continuous,w,"intersection"
    return best[1],best[2],"grid"


def evaluate(x,held,knots,w,truth):
    estimate=features(held.x,knots) @ w
    oracle=features(held.x,truth) @ TRUE_W
    nll,_=log_terms(estimate,held.t,held.seen)
    return dict(test_nll=nll,field_rmse=float(np.sqrt(np.mean((estimate-oracle)**2))),
                knot_mean_abs_error=float(np.mean(np.abs(knots-truth))) if len(knots)==2 else None,
                both_knots_within_0_1=bool(np.all(abs(knots-truth)<=.1)) if len(knots)==2 else None,
                knots=list(knots),output_weights=w.tolist())


def derivative_test():
    train,_,_=generate(18529,17)
    theta=np.r_[[-.34,.31],TRUE_W.ravel()*.75]
    analytic=objective(theta,train)[1]
    eye=np.eye(len(theta))*1e-5
    fd=np.array([(objective(theta+e,train)[0]-objective(theta-e,train)[0])/2e-5 for e in eye])
    error=float(max(abs(analytic-fd)))
    assert error<1e-6,error
    return dict(maximum_absolute_error=error,analytic=analytic.tolist(),finite_difference=fd.tolist())


def main():
    checks=derivative_test()
    rows=[]
    for seed in SEEDS:
        for repeats in [64,1024]:
            train,held,truth=generate(seed,repeats)
            started=perf_counter()
            x,y,n,discarded,floored=empirical_targets(train)
            targets_cost=perf_counter()-started
            methods={}
            for name,k in [("direct_affine",np.array([])),("direct_fixed",np.array([-.4,.4])),("direct_learned",None)]:
                start=perf_counter()
                if k is None:
                    k,w,source=fit_hidden_direct(x,y,n)
                else:
                    _,w=fit_affine(x,y,n,k);source="fixed"
                fit_time=perf_counter()-start+targets_cost
                methods[name]=dict(**evaluate(x,held,k,w,truth),seconds=fit_time,selection=source)
            bp_trials=fit_bp(train)
            best=min(bp_trials,key=lambda d:d["objective"])
            for name,fit,total in [("bp_multi",best,sum(r["seconds"] for r in bp_trials)),
                                   ("bp_single",bp_trials[1],bp_trials[1]["seconds"])]:
                t=np.array(fit["theta"])
                methods[name]=dict(**evaluate(x,held,t[:2],t[2:].reshape(4,2),truth),seconds=total,
                                   training_nll=fit["objective"])
            exact,w,_=fit_hidden_direct(X_TRAIN,features(X_TRAIN,truth) @ TRUE_W,np.ones(len(X_TRAIN)))
            rows.append(dict(seed=seed,repeats=repeats,truth=truth.tolist(),held_rows=held.t.size,
                             dropped_keys=discarded,floored_keys=floored,methods=methods,bp_trials=bp_trials,
                             noiseless_knot_max_error=float(np.max(abs(exact-truth)))))
            print(seed,repeats,methods["direct_learned"]["test_nll"],methods["bp_multi"]["test_nll"],flush=True)
    doc=dict(protocol="PROTOCOL.md",source_scope="one input, two learned positive-slope ReLU units, affine skip",
             dtype="float64",cpu_threads=1,python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
             gradient_check=checks,training_x=X_TRAIN.tolist(),true_output_weights=TRUE_W.tolist(),rows=rows)
    Path(__file__).with_name("results.json").write_text(json.dumps(doc,indent=2)+"\n")


if __name__=="__main__":
    with threadpool_limits(limits=1):
        main()
