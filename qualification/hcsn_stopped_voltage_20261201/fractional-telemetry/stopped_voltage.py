"""Train a drift head with partial voltage telemetry on the published Allen cohorts."""
import argparse
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path
from time import perf_counter
import sys

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import PchipInterpolator
from scipy.optimize import minimize
from scipy.special import log_ndtr
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "theory"))
from he_xiong_reference import RolloverCell

FILES = {
    "train": ("history_train.json.gz", "db00d5d5cd898490e60c9ccb2d42033719e7aaffd77adf0387d4fb900a103d15"),
    "fifth": ("history_external.json.gz","e75addf4a4b4f560057d486fad0005ea139e391b4ec13e1de842314a99ea7fdd"),
    "sixth": ("hazard_external.json.gz","7e588e57426a1c698efa6f362459c8e276e78df12675e01be8ce8d3f8969bc92"),
}
LOG2PI = np.log(2*np.pi)

@dataclass
class Windows:
    x: np.ndarray
    y: np.ndarray
    t: np.ndarray
    hit: np.ndarray
    weights: np.ndarray
    design: np.ndarray
    mask_keys: np.ndarray
    donor: np.ndarray

def read(path, digest):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    data = json.load(gzip.open(path))
    batches, weights, keys, donor = [], [], [], []
    for identity, group in sorted(data.items()):
        sub = np.asarray(group["rows"], dtype=float)
        batches.append(sub)
        weights.extend(np.full(len(sub), 1/(len(data)*len(sub))))
        donor.extend([identity]*len(sub))
        for idx in range(len(sub)):
            hashed = hashlib.sha256(f"telemetry-20261201/{identity}/{idx}".encode()).digest()
            keys.append(int.from_bytes(hashed[:8],"big")/2**64)
    x, i, s, t, ev, y, _, v2, v8 = np.concatenate(batches).T
    features = np.column_stack((np.ones_like(t),i,s,i*s,x-1,(x-1)**2,v2,v8))
    return Windows(x,y,t,ev.astype(bool),np.array(weights),features,np.array(keys),np.array(donor))

def coordinates(name):
    if name == "flat":
        return lambda x:x, lambda x:np.ones_like(x)
    cell = RolloverCell()
    grid = np.linspace(0,6,6001)
    equity = np.array([cell.equity(x/2) for x in grid])/cell.boundary
    debt = np.array([cell.bond(x/2) for x in grid])
    shortfall = (cell.amortized+cell.terminal-debt)/cell.boundary
    assert np.min(equity)>=-1e-9 and np.min(shortfall)>=-1e-9
    variance = 1 + equity/(1+equity) + shortfall/(1+shortfall)
    coord = PchipInterpolator(grid,cumulative_trapezoid(variance**-.5,grid,initial=0),extrapolate=False)
    return coord, coord.derivative()

def survival(a, mu, time, gradient=False):
    sd = np.sqrt(time)
    z = (a+mu*time)/sd
    z2 = (mu*time-a)/sd
    first = log_ndtr(z)
    image = -2*mu*a+log_ndtr(z2)
    delta = image-first
    if np.any(delta>=0):
        raise ValueError("Reflection formula lost precision.")
    ls = first+np.log(-np.expm1(delta))
    if not gradient:
        return ls
    reflected = np.exp(image-ls)
    dmu = 2*a*reflected
    da = 2*np.exp(-.5*z*z-.5*LOG2PI-ls)/sd+2*mu*reflected
    return ls,dmu,da

class Likelihood:
    def __init__(self,windows,geometry,observe):
        transform, gradient = geometry
        self.windows = windows
        self.start = transform(windows.x)
        self.end = transform(windows.y)
        self.jacobian = gradient(windows.y)
        self.endpoint = (~windows.hit)&(windows.mask_keys<observe)
        self.missing = (~windows.hit)&(~self.endpoint)
        assert np.isfinite(self.start).all() and np.isfinite(self.end).all()

    def contributions(self, params):
        w = self.windows
        k = params[0]
        mu = w.design@params[1:]
        h, e, m = w.hit, self.endpoint, self.missing
        dx = self.end-self.start
        time = w.t
        residual = k*dx-mu*time
        # Every hit ends at the wall, so dx = -start. The remaining factor is drift-free.
        ll = -.5*(LOG2PI+np.log(time)+residual*residual/time) + np.log(k)
        dk = 1/k-residual*dx/time
        dm = residual.copy()
        ll[h] += np.log(self.start[h]/time[h])
        q = 2*self.start[e]*self.end[e]/time[e]
        qk = q*k*k
        ll[e] += np.log(-np.expm1(-qk))+np.log(self.jacobian[e])
        dk[e] += 2*k*q*np.exp(-qk)/(-np.expm1(-qk))
        if np.any(m):
            ls, dmu, da = survival(k*self.start[m],mu[m],time[m],True)
            ll[m], dm[m], dk[m] = ls,dmu,da*self.start[m]
        return ll,dk,dm

    def objective(self, params):
        ll, dk, dm = self.contributions(params)
        w = self.windows
        return -w.weights@ll,-np.r_[w.weights@dk, w.design.T@(w.weights*dm)]

    def fit(self):
        initial = np.r_[4.,np.zeros(self.windows.design.shape[1])]
        bounds = [(1e-3,1e3)]+[(None,None)]*(len(initial)-1)
        stamp = perf_counter()
        result = minimize(self.objective,initial,jac=True,method="L-BFGS-B",bounds=bounds,
                          options=dict(maxiter=1600,ftol=1e-14,gtol=3e-8,maxls=45))
        if not result.success or np.linalg.norm(result.jac,np.inf)>1e-4:
            raise RuntimeError((result.message, result.jac))
        return result.x, dict(seconds=perf_counter()-stamp,nfev=int(result.nfev),
            max_abs_gradient=float(np.linalg.norm(result.jac,np.inf)),train_nll=float(result.fun))

def scoring(w,geometry,params):
    full = Likelihood(w,geometry,1.)
    ll,_,_ = full.contributions(params)
    timeonly = Likelihood(w,geometry,0.).contributions(params)[0]
    mu = w.design@params[1:]
    probability = -np.expm1(survival(params[0]*full.start,mu,np.full(len(w.t),20.)))
    grouped = {}
    for d in np.unique(w.donor):
        idx = w.donor==d
        grouped[d] = [float(-ll[idx].mean()),float(-timeonly[idx].mean()),float(probability[idx].sum()),int(w.hit[idx].sum())]
    return dict(joint_nll=float(-w.weights@ll), time_nll=float(-w.weights@timeonly),
                expected=float(probability.sum()), observed=int(w.hit.sum()),donors=grouped)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    datasets={key:read(args.data/name,dig) for key,(name,dig) in FILES.items()}
    train=datasets["train"]
    assert len(set.union(*[set(w.donor) for w in datasets.values()]))==60
    summary={}
    for name in ("flat","native_prices"):
        start=perf_counter()
        geo=coordinates(name)
        summary[name]={"geometry_setup_seconds":perf_counter()-start,"fits":{}}
        for obs in (0.,.1,1.):
            obj=Likelihood(train,geo,obs)
            p,fit=obj.fit()
            # Check score independently at a nonequilibrium parameter vector.
            point=np.r_[5.,np.linspace(-.04,.05,8)]
            vec=np.linspace(-.5,.65,9)
            eps=1e-5
            fd=(obj.objective(point+eps*vec)[0]-obj.objective(point-eps*vec)[0])/(2*eps)
            err=abs(fd-obj.objective(point)[1]@vec)
            assert err<1e-6,(err,name,obs)
            row=dict(parameters=p.tolist(),observed_survivor_endpoints=int(obj.endpoint.sum()),directional_error=float(err),
                    fit=fit,held={key:scoring(w,geo,p) for key,w in datasets.items() if key!="train"})
            summary[name]["fits"][str(obs)]=row
            print(name,obs,fit,[(key,round(v["time_nll"],4),round(v["joint_nll"],4),round(v["expected"],2)) for key,v in row["held"].items()],flush=True)
    args.output.write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
