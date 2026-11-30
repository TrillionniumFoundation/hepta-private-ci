"""Monte Carlo enclosure of the pair covariance using Brownian bridge bounds per tick."""
import argparse
import json
from pathlib import Path
import numpy as np
from common_index import analyze

def block(rho, n, ticks, rng):
    r=analyze(rho)
    x=.25
    dt=1/ticks
    a=r["relative_vol"]
    load=r["common_loading"]
    own=np.sqrt(a*a-load*load)
    mu=r["ordinary_log_drift"]
    rate=r["marginal_rate"]
    pos=np.full((2,n),x)
    survival=np.ones_like(pos)
    lower=np.ones(n)
    upper=np.ones(n)
    for i in range(ticks):
        step=mu*dt+np.sqrt(dt)*(load*rng.normal(size=n)+own*rng.normal(size=(2,n)))
        new=pos+step
        both_positive=(pos>0)&(new>0)
        k=np.maximum(pos*new,0)*(-2/(a*a*dt))
        marg=np.where(both_positive,-np.expm1(k),0.)
        survival*=marg
        lower*=np.maximum(0.,marg.sum(axis=0)-1)
        upper*=np.minimum(marg[0],marg[1])
        pos=new
    # Known marginal survival is a control variate for the pair event.
    s=1-rate
    cv=s*(survival.sum(axis=0)-2*s)
    return np.array([(lower-s*s-cv).mean(),(upper-s*s-cv).mean(),
                     (1-survival).mean(),(upper-lower).mean()])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);opts=p.parse_args()
    out={}
    for ri,rho in enumerate((-.5,.25,.8,.20/.23)):
        results=[]
        for seed in range(24):
            results.append(block(rho,4096,64,np.random.default_rng(6814+ri*100+seed)))
        a=np.stack(results); mean=a.mean(axis=0); se=a.std(axis=0,ddof=1)/np.sqrt(len(a))
        out[str(rho)]={'per_independent_batch':a.tolist(),'mean':mean.tolist(),'mc_standard_error':se.tolist(),
             'covariance_floor_from_endpoint':analyze(rho)['endpoint_covariance_floor'],
             'bounds':'Distribution-free Frechet bounds conditional on the exact grid endpoints. Means retain Monte Carlo uncertainty.',
             'samples':24*4096,'ticks':64}
    opts.output.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:[v['mean'],v['mc_standard_error']] for k,v in out.items()}))
