"""Conditional direct cell identification using paired local targets, with noise stress."""
import hashlib
import json
import time
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.special import ndtr
from threadpoolctl import threadpool_limits

from boundary_digits import DRIFT, NU, SEEDS, VOL


def channels_jac(x, t, jac=False):
    s = VOL*np.sqrt(t)
    a,b = (-x-DRIFT*t)/s, (-x+DRIFT*t)/s
    k = -2*DRIFT/VOL**2
    e = (np.expm1(x)-np.expm1(NU*x)/NU)*np.exp(-x)
    p = ndtr(a) + np.exp(k*x)*ndtr(b)
    if not jac:
        return np.column_stack((e,p))
    # Jacobian with respect to log(x), log(T).
    de = x*(1-1/NU)*(np.exp(-x)-np.exp((NU-1)*x))
    f = x*np.exp(-(x+DRIFT*t)**2/(2*VOL**2*t))/(VOL*np.sqrt(2*np.pi*t**3))
    dp = x*(-np.exp(-a*a/2)/(s*np.sqrt(2*np.pi))+np.exp(k*x)*(k*ndtr(b)
                - np.exp(-b*b/2)/(s*np.sqrt(2*np.pi))))
    return de, dp, t*f


def design(c, da, db, dt):
    zero = np.zeros_like(c)
    row_e = np.hstack((da[:,None]*c,zero))
    row_p = np.hstack((db[:,None]*c,dt[:,None]*c))
    return np.stack((row_e,row_p),axis=1).reshape(2*len(c),-1)


def predict(c, theta, jac=False):
    da, db = np.split(theta,2)
    x, t = np.exp(c @ da), np.exp(c @ db)
    if jac:
        return design(c, *channels_jac(x,t,True))
    return channels_jac(x,t)


def bisect(target, low, high, equation):
    lo, hi = np.full_like(target,low), np.full_like(target,high)
    for _ in range(45):
        mid = 0.5*(lo+hi)
        mask = equation(mid) < target
        lo, hi = np.where(mask,mid,lo), np.where(mask,hi,mid)
    return 0.5*(lo+hi)


def direct(c, y, weighted):
    x = bisect(y[:,0],1e-6,3.0,
               lambda x:(np.expm1(x)-np.expm1(NU*x)/NU)*np.exp(-x))
    t = bisect(y[:,1],0.05,5.0,lambda t:channels_jac(x,t)[:,1])
    lx, lt = np.log(x), np.log(t)
    if not weighted:
        return np.linalg.lstsq(c,np.column_stack((lx,lt)),rcond=None)[0].T.ravel(),1
    de, dp, dt = channels_jac(x,t,True)
    mat = design(c,de,dp,dt)
    rhs = np.column_stack((de*lx,dp*lx+dt*lt)).ravel()
    return np.linalg.lstsq(mat,rhs,rcond=None)[0],1


def one(seed, level, noise):
    rng = np.random.default_rng(seed)
    make_c = lambda n: np.column_stack((np.ones(n),rng.uniform(-1,1,size=(n,5))))
    c, ct = make_c(160), make_c(1000)
    theta = np.r_[np.log(level),rng.uniform(-0.2,0.2,5),0.0,rng.uniform(-0.25,0.25,5)]
    parent = theta + rng.normal(scale=0.30,size=theta.shape)
    # Same random directions and standard normal errors across location/noise sweeps.
    y = predict(c,theta) + noise*rng.normal(size=(len(c),2))
    yt = predict(ct,theta)
    def fit_gradient():
        r = least_squares(lambda d:(predict(c,d)-y).ravel(),parent,
                jac=lambda d:predict(c,d,True),method="lm",max_nfev=500,
                ftol=1e-10,xtol=1e-10,gtol=1e-10)
        return r.x,int(r.nfev)
    solvers = {"inverse_ls":lambda:direct(c,y,False),"inverse_gls":lambda:direct(c,y,True),
               "joint_lm":fit_gradient}
    result = {}
    for key in rng.permutation(list(solvers)):
        start = time.perf_counter()
        estimate, ev = solvers[key]()
        elapsed = time.perf_counter()-start
        pred = predict(ct,estimate)
        result[key] = {"update_s":elapsed,"nfev":ev,"coordinate_parameter_rmse":
                       float(np.sqrt(np.mean((estimate-theta)**2))),
                       "test_channel_rmse":float(np.sqrt(np.mean((yt-pred)**2)))}
    result["parent"] = {"test_channel_rmse":float(np.sqrt(np.mean((yt-predict(ct,parent))**2)))}
    return {"seed":seed,"x_center":level,"noise_sd":noise,"methods":result}


def main():
    with threadpool_limits(limits=1):
        one(134,0.4,0.001)
        rows = [one(s,x,n) for s in SEEDS for x in (0.35,0.035) for n in (0.,0.001,0.01)]
    summary = []
    for x in (0.35,0.035):
        for n in (0.,0.001,0.01):
            rr = [r["methods"] for r in rows if r["x_center"]==x and r["noise_sd"]==n]
            summary.append({"x_center":x,"noise_sd":n,"medians":{k:{
                m:float(np.median([r[k][m] for r in rr])) for m in rr[0][k]} for k in rr[0]}})
    out = {"source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "support":160,"test":1000,"features_including_intercept":6,
           "summary":summary,"rows":rows}
    Path("inverse_channel_edit_results.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__ == "__main__":
    main()
