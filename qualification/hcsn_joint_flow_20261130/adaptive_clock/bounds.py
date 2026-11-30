"""Passage-count bounds with predictable drift and variance; exact event-clock diagnostics."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import log_ndtr, ndtr

HERE=Path(__file__).resolve().parent
DISTANCES=np.array([.17,.22,.25,.28])
CUMULATIVE=np.cumsum(DISTANCES)
SAMPLES=150000
RATE=.38**2
BETA=.65/RATE


def first_hit(level,variance_time,beta):
    positive=np.maximum(variance_time,1e-15)
    sd=np.sqrt(positive)
    first=ndtr((beta*positive-level)/sd)
    mirror=np.exp(2*beta*level+log_ndtr(-(beta*positive+level)/sd))
    return np.where(variance_time>0,first+mirror,0.)


def bracket(radius,dead):
    budget=np.maximum(1.-dead*np.arange(len(DISTANCES)),0.)
    low=first_hit(CUMULATIVE,budget*RATE*(1-radius), BETA*(1-radius))
    high=first_hit(CUMULATIVE,budget*RATE*(1+radius), BETA*(1+radius))
    return low,high


def finite_feedback(runtime):
    expected={"pricing.py":"fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35",
              "put_pricing.py":"f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac"}
    for name,digest in expected.items():
        if hashlib.sha256((runtime/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("Wrong price source")
    sys.path.insert(0,str(runtime))
    from pricing import Prices, Contract
    from put_pricing import common_wall_put
    price=Prices(Contract())
    grid=np.linspace(0.,2.4,1001)
    eq=np.array([price.equity(float(x))/price.boundary for x in grid])
    put=np.array([common_wall_put(float(x),price.boundary,price.gamma)/price.boundary for x in grid])
    return lambda margin: np.interp(margin,grid,np.tanh(2*(put-eq)))


def adaptive_grid(rng,radius,signal):
    where=np.zeros(SAMPLES)
    maximum=where.copy()
    thresholds=np.r_[CUMULATIVE,CUMULATIVE[-1]+.28*np.arange(1,60)]
    for j in range(8):
        ix=np.minimum(np.searchsorted(thresholds,maximum,side="right"),len(thresholds)-1)
        gap=np.maximum(thresholds[ix]-where,0.)
        price_force=signal(gap)
        q=RATE*(1+radius*np.tanh(1.5*price_force+.4*np.sin(2*np.pi*j/8)))
        beta=BETA*(1+radius*np.tanh(2*price_force+.5*np.tanh(where)))
        diff=q/8
        endpoint=where+diff*beta+np.sqrt(diff)*rng.standard_normal(SAMPLES)
        interior=.5*(where+endpoint+np.sqrt((where-endpoint)**2+2*diff*rng.exponential(size=SAMPLES)))
        maximum=np.maximum(maximum,interior)
        where=endpoint
    return (maximum[:,None]>=CUMULATIVE).mean(axis=0)


def adaptive_refractory(rng,radius,dead):
    elapsed=np.zeros(SAMPLES)
    recent=np.full(SAMPLES,.17/.65)
    result=[]
    for i,d in enumerate(DISTANCES):
        pulse=np.tanh(2*(recent-.18)+.4*(-1)**i)
        q=RATE*(1+radius*pulse)
        beta=BETA*(1-radius*pulse)
        inward=q*beta
        recent=rng.wald(d/inward,d*d/q)
        elapsed+=recent+(dead if i else 0.)
        result.append(float(np.mean(elapsed<=1.)))
    return np.array(result)


def study(runtime):
    signal=finite_feedback(runtime)
    out={}
    for i,radius in enumerate((0.,.05,.2,.4)):
        for dead,fn in [(0.,adaptive_grid),(.07,adaptive_refractory)]:
            rng=np.random.default_rng([20261130,943,i,int(dead*100)])
            empirical=fn(rng,radius,signal if dead==0 else dead)
            lo,hi=bracket(radius,dead)
            se=np.sqrt(np.maximum(empirical*(1-empirical),1/SAMPLES)/SAMPLES)
            violation=np.maximum(0,np.maximum(lo-empirical,empirical-hi))
            if np.any(violation>5*se+1/SAMPLES):
                raise ArithmeticError("A count frequency is outside its simultaneous comparison band")
            base=bracket(0.,dead)[0]
            out[f"radius={radius},dead={dead}"]={"low":lo.tolist(),"high":hi.tolist(),"empirical":empirical.tolist(),
                "max_band_width":float(max(hi-lo)),"mean_count_capped_bounds":[float(lo.sum()),float(hi.sum())],
                "mean_count_capped_mc":float(empirical.sum()),"maximum_frozen_error":float(max(abs(empirical-base))),
                "max_outside_in_standard_errors":float(max(violation/se))}
    return {"samples_per_scenario":SAMPLES,"distances":DISTANCES.tolist(),"baseline_variance_rate":RATE,
            "baseline_inward_drift_in_variance_time":BETA,"protocol_sha256":hashlib.sha256((HERE/"PROTOCOL.md").read_bytes()).hexdigest(),"scenarios":out}


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("runtime",type=Path)
    args=ap.parse_args()
    (HERE/"results.json").write_text(json.dumps(study(args.runtime),indent=2)+"\n")
