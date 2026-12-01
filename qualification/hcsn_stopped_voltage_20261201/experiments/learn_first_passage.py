"""Fit and compare exact first-passage and survival baselines on unseen subjects."""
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

HORIZONS = np.array([0.35, 0.70, 1.05, 1.40, 1.75, 2.10])
SEEDS = (12481, 27539, 49757, 70163)
TRUTH = {
    "distance": np.array([-0.15, 0.35, -0.24, 0.24, 0.12, 0.05]),
    "speed": np.array([-0.45, -0.22, 0.38, -0.18, 0.16, -0.10]),
    "weibull_log_rate": np.array([-0.15, 0.48, -0.30, 0.35, 0.18, -0.25]),
    "weibull_shape": 2.8,
}


@dataclass
class Data:
    x: np.ndarray
    t: np.ndarray
    observed: np.ndarray
    true_t: np.ndarray


def generate(seed, mechanism):
    design, first_passage, weibull = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)]
    subjects = np.repeat(design.uniform(-1,1,(160,2)), 12, axis=0)
    stimulus = design.uniform(-1,1,len(subjects))
    a,b = subjects.T
    x = np.column_stack([np.ones_like(a),a,b,stimulus,a*stimulus,b*b-1/3])
    censor = design.uniform(0.4,3,len(x))
    if mechanism == "first_passage":
        distance = np.exp(x @ TRUTH["distance"])
        speed = np.exp(x @ TRUTH["speed"])
        true_t = first_passage.wald(distance/speed,distance**2)
    else:
        true_t = (weibull.exponential(size=len(x))/np.exp(x @ TRUTH["weibull_log_rate"]))**(1/TRUTH["weibull_shape"])
    censored_t = np.minimum(true_t,censor)
    return [Data(x[s],censored_t[s],true_t[s]<=censor[s],true_t[s])
            for s in [slice(0,80*12),slice(80*12,100*12),slice(100*12,None)]]


def log_survival_wald(distance,speed,t):
    w = np.sqrt(t)
    a = log_ndtr((distance-speed*t)/w)
    b = 2*distance*speed + log_ndtr((-distance-speed*t)/w)
    return a + np.log(-np.expm1(np.minimum(b-a,-np.finfo(float).eps)))


def predictions(model, weights, x, t, bins=0):
    if model == "first_passage":
        a, b = weights.reshape(2,-1)
        distance = np.exp(x @ a)
        speed = np.exp(x @ b)
        log_survival = log_survival_wald(distance,speed,t)
        log_density = np.log(distance)-0.5*np.log(2*np.pi)-1.5*np.log(t)-(distance-speed*t)**2/(2*t)
    elif model in ("weibull","exponential"):
        if model == "weibull":
            rate, shape = np.exp(x @ weights[:-1]), np.exp(weights[-1])
        else:
            rate, shape = np.exp(weights[0]), 1.
        log_survival = -rate*t**shape
        log_density = np.log(rate*shape)+(shape-1)*np.log(t)+log_survival
    else:
        exposure, index = risk_exposure(t,bins)
        log_rate = x @ weights.T
        log_survival = -(exposure*np.exp(log_rate)).sum(axis=1)
        log_density = log_rate[np.arange(len(t)),index]+log_survival
    return log_survival, log_density


def risk_exposure(t,bins):
    width = 3/bins
    left = np.arange(bins)*width
    exposure = np.maximum(t[:,None]-left,0.)
    exposure[:,:-1] = np.minimum(exposure[:,:-1],width)
    return exposure, np.minimum((t/width).astype(int),bins-1)


def loss(model,weights,data,bins=0):
    log_survival, log_density = predictions(model,weights,data.x,data.t,bins)
    return float(-np.where(data.observed,log_density,log_survival).mean())


def piecewise_fit(data, bins, ridge):
    """The convex counting-process likelihood and its analytic first derivative."""
    x,t,observed = data.x,data.t,data.observed
    exposure, index = risk_exposure(t,bins)
    events = np.zeros_like(exposure)
    events[np.arange(len(t)),index] = observed
    def obj(flat):
        w = flat.reshape(bins,-1)
        h = x @ w.T
        intensity = exposure * np.exp(h)
        value = (intensity-events*h).sum() + ridge/2*(flat @ flat)
        gradient = (intensity-events).T @ x + ridge*w
        return value/len(x), gradient.ravel()/len(x)
    ans = minimize(obj,np.zeros(bins*x.shape[1]),jac=True,method="L-BFGS-B",
                   bounds=[(-7,7)]*(bins*x.shape[1]),options={"ftol":1e-12,"gtol":1e-7,"maxiter":350})
    return ans.x.reshape(bins,-1), bool(ans.success)


def fit(model,train,dev):
    k = train.x.shape[1]
    if model == "exponential":
        return np.array([np.log(train.observed.sum()/train.t.sum())]),0,dict(fits=1,successful_fits=1)
    if model == "piecewise":
        configs = []
        for bins in [4,8,12]:
            for ridge in [0.5,3.0]:
                w,ok = piecewise_fit(train,bins,ridge)
                configs.append((loss(model,w,dev,bins),w,bins,ridge,ok))
        _,w,bins,ridge,_ = min(configs,key=lambda z:z[0])
        return w,bins,dict(fits=len(configs),successful_fits=sum(row[-1] for row in configs),ridge=ridge)
    size = 2*k if model=="first_passage" else k+1
    # Shared, fixed coefficient bounds keep all optimization evaluations finite.
    bounds = [(-1.5,1.5)]*size
    ans = minimize(lambda w:loss(model,w,train),np.zeros(size),method="L-BFGS-B",
                   bounds=bounds,options={"ftol":1e-12,"gtol":1e-6,"maxiter":300})
    return ans.x,0,dict(fits=1,successful_fits=int(ans.success),iterations=int(ans.nit))


def main():
    rows = []
    with threadpool_limits(limits=1):
        for seed in SEEDS:
            for gen in ("first_passage","weibull"):
                train,dev,test = generate(seed,gen)
                # Counterbalance method execution order independently of labels.
                order = np.random.default_rng(seed).permutation(["first_passage","weibull","piecewise","exponential"])
                for model in order:
                    start = perf_counter()
                    weights,bins,status = fit(model,train,dev)
                    fit_seconds = perf_counter()-start
                    surv = np.vstack([np.exp(predictions(model,weights,test.x,np.full_like(test.t,h),bins)[0])
                                      for h in HORIZONS])
                    actual = test.true_t[None,:] > HORIZONS[:,None]
                    rows.append(dict(generator=gen,model=str(model),seed=seed,bins=bins,**status,
                                     heldout_censored_nll=loss(model,weights,test,bins),
                                     mean_brier=float(np.mean((surv-actual)**2)),
                                     observed_fraction=float(test.observed.mean()),
                                     mean_signed_calibration_by_horizon=(surv-actual).mean(axis=1).tolist(),
                                     fit_seconds=fit_seconds,weights=weights.tolist()))
    summary = {}
    for gen in ("first_passage","weibull"):
        summary[gen] = {}
        for model in ("first_passage","weibull","piecewise","exponential"):
            subset=[x for x in rows if x["model"]==model and x["generator"]==gen]
            summary[gen][model] = {key:float(np.mean([r[key] for r in subset])) for key in
                                   ["heldout_censored_nll","mean_brier","fit_seconds"]}
    result = dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),
                  threads=1,subjects_by_split=[80,20,60],trials_per_subject=12,horizons=HORIZONS.tolist(),
                  truth={k:np.asarray(v).tolist() for k,v in TRUTH.items()}, summary=summary,rows=rows)
    Path(__file__).with_name("first_passage_learning_results.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
    assert all(row["successful_fits"]==row["fits"] for row in rows)


if __name__ == "__main__":
    main()
