"""Identify normalized distance and drift from two event-before-expiry bits."""
import json
from pathlib import Path
import numpy as np


def probabilities(u,v,rates):
    s=np.sqrt(v[:,None]**2 + 2*rates)
    loss=(2*u[:,None]*rates)/(s+v[:,None])
    return np.exp(-loss)


def invert(p,rates):
    ell=-np.log(p)
    values=rates/ell
    with np.errstate(divide="ignore",invalid="ignore"):
        slope=(values[:,1]-values[:,0])/(ell[:,1]-ell[:,0])
        intercept=values[:,0]-slope*ell[:,0]
        distance=1/np.sqrt(2*slope)
        speed=distance*intercept
    admissible=(ell[:,1]>ell[:,0]) & (slope>0) & np.isfinite(speed) & (speed>0)
    return distance,speed,admissible


def main():
    rng=np.random.default_rng(384457)
    u,v=np.exp(rng.uniform(np.log(0.4),np.log(1.6),(2,5000)))
    reports=[]
    for rates in [np.array([.05,.10]), np.array([.2,2.]),np.array([.1,8.])]:
        p=probabilities(u,v,rates)
        du,dv,valid=invert(p,rates)
        assert valid.all() and max(abs(du/u-1).max(),abs(dv/v-1).max()) < 1e-9
        ell=-np.log(p)
        s=np.sqrt(v[:,None]**2+2*rates)
        # Information from one independent binary observation at each rate.
        jac=v*ell.prod(axis=1)*(1/s[:,0]-1/s[:,1])
        det=(p/(1-p)).prod(axis=1)*jac**2
        for per_rate in [64,1024,8192]:
            counts=rng.binomial(per_rate,p)
            estimate=(counts+.5)/(per_rate+1)
            a,b,keep=invert(estimate,rates)
            rd,rv=abs(a[keep]/u[keep]-1),abs(b[keep]/v[keep]-1)
            reports.append(dict(rates=rates.tolist(),observations_per_rate=per_rate,
                                total_keys=len(u),admissible=int(keep.sum()),
                                inadmissible_fraction=float(1-keep.mean()),
                                median_distance_relative_error_among_admissible=float(np.median(rd)),
                                median_speed_relative_error_among_admissible=float(np.median(rv)),
                                all_keys_both_within_25_percent=float(((rd<=.25)&(rv<=.25)).sum()/len(u)),
                                median_log_parameter_fisher_determinant_per_observation_pair=float(np.median(det))))
    result=dict(seed=384457,distribution="independent log-uniform distance and speed in [0.4, 1.6]",
                n=5000,assumption="unit diffusion, fixed coefficients during each exponential observation",
                rows=reports)
    Path(__file__).with_name("dual_expiry_results.json").write_text(json.dumps(result,indent=2)+"\n")
    for r in reports:
        print(r["rates"],r["observations_per_rate"],r["inadmissible_fraction"],r["all_keys_both_within_25_percent"])


if __name__=="__main__":
    main()
