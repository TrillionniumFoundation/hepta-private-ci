"""Finite point-population observability from boundary crossings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.linalg import eigh, hankel
from scipy.optimize import linprog
from scipy.special import log_ndtr
from threadpoolctl import threadpool_limits

from study import Chart, load_source


def hits(x, time, drift, sigma):
    s=sigma*np.sqrt(time)
    return np.exp(log_ndtr((-x-drift*time)/s))+np.exp(-2*drift*x/sigma**2+log_ndtr((-x+drift*time)/s))


def estimate_gap(rows, target, nodes):
    # Two positive probability laws with identical monitored probes.
    dictionary=rows/np.max(abs(rows),axis=1)[:,None]
    k,n=dictionary.shape
    equality=np.vstack((np.r_[np.ones(n),np.zeros(n)],np.r_[np.zeros(n),np.ones(n)],
                        np.column_stack((dictionary[1:],-dictionary[1:]))))
    rhs=np.r_[1.,1.,np.zeros(k-1)]
    opts={"primal_feasibility_tolerance":1e-10,"dual_feasibility_tolerance":1e-10}
    p=linprog(np.r_[-target,target],A_eq=equality,b_eq=rhs,bounds=(0,None),method="highs",options=opts)
    if not p.success: raise RuntimeError(p.message)
    first,second=np.split(p.x,2)
    # Independent minimax approximation dual, optimized directly over output coefficients.
    approx=linprog(np.r_[np.zeros(k),1.],
                   A_ub=np.column_stack((np.row_stack((dictionary.T,-dictionary.T)),-np.ones(2*n))),
                   b_ub=np.r_[target,-target],bounds=[(None,None)]*k+[(0,None)],method="highs",options=opts)
    if not approx.success: raise RuntimeError(approx.message)
    def masses(weights):
        return [[float(nodes[i]),float(weights[i])] for i in np.flatnonzero(weights>1e-12)]
    return dict(gap=float((first-second)@target),first=float(first@target),second=float(second@target),
                dual_twice_best_uniform_error=float(2*approx.fun),primal_equality_error=float(abs(equality@p.x-rhs).max()),
                first_population=masses(first),second_population=masses(second))


def sparse_inverse(moments, step):
    k=len(moments)//2
    h0=hankel(moments[:k],moments[k-1:2*k-1])
    h1=hankel(moments[1:k+1],moments[k:2*k])
    nodes=eigh(h1,h0,eigvals_only=True)
    if not np.all((nodes>0)&(nodes<1)):
        raise ValueError("moments imply atoms outside the positive continuation state")
    weights=np.linalg.solve(np.vander(nodes,k,increasing=True).T,moments[:k])
    if np.min(weights)<0:
        raise ValueError("moments imply negative masses")
    index=np.argsort(-nodes)
    return -np.log(nodes[index])/step,weights[index]


def probes(chart):
    rng=np.random.default_rng(2012)
    mu=chart.base.mu; sigma=chart.base.p.sigma
    step=2+max(0,2*mu/sigma**2)
    rows=[]
    for n in (3,5,8,12,16):
        x=np.linspace(.025,1.20,n)
        p=np.exp(rng.normal(size=n)); p/=p.sum()
        kappa=step*np.arange(1,n)
        disc=sigma**2*kappa**2/2-mu*kappa
        transformed=(mu+np.sqrt(mu**2+2*disc*sigma**2))/sigma**2
        sensors=np.row_stack((np.ones(n),np.exp(-transformed[:,None]*x)))
        v=np.vander(np.exp(-step*x),n,increasing=True).T
        y=sensors@p
        estimated=np.linalg.solve(v,y)
        noise=1e-8*rng.normal(size=n); noise[0]=0
        perturbed=np.linalg.solve(v,y+noise)
        rows.append(dict(atoms=n,cond=float(np.linalg.cond(v)),
                         actual_vs_polynomial=float(abs(sensors-v).max()),
                         noiseless_mass_max_error=float(abs(estimated-p).max()),
                         perturbed_mass_max_error=float(abs(perturbed-p).max()),
                         perturbed_has_negative_mass=bool(min(perturbed)<0)))
    sparse=[]
    for n in (2,3,4,5):
        x=np.linspace(.045,.86,n)+rng.uniform(-.016,.016,n)
        p=rng.uniform(.3,1.1,n); p/=p.sum()
        moments=np.exp(-step*np.outer(np.arange(2*n),x))@p
        xx,pp=sparse_inverse(moments,step)
        altered=0; err=[]
        for replicate in range(100):
            noise=rng.normal(scale=1e-8,size=2*n); noise[0]=0
            try:
                xn,pn=sparse_inverse(moments+noise,step)
            except (ValueError,np.linalg.LinAlgError):
                altered+=1
                continue
            err.append(float(abs(xn-x).max()))
        sparse.append(dict(atoms=n,probes=2*n-1,noiseless_margin_max_error=float(abs(xx-x).max()),
                           noiseless_mass_max_error=float(abs(pp-p).max()),noisy_invalid_of_100=altered,
                           noisy_median_max_margin_error_on_valid=float(np.median(err)) if err else None))
    return dict(h=step,known_grid=rows,sparse_unknown=sparse)


def main():
    parser=argparse.ArgumentParser();parser.add_argument("native",type=Path)
    parser.add_argument("--out",type=Path,default=Path("population.json"));args=parser.parse_args()
    prices=load_source(args.native/"pricing.py","fd5b687c3fc28cdd1451260d1f31cacf2b77e474e672466d47d2c06f300a1c35")
    put=load_source(args.native/"put_pricing.py","f95f801fb0f80933bd3058ced4f40f1aafe9c8f9e5a0b0daabd843d53960c7ac").common_wall_put
    chart=Chart(prices.Contract(),prices.Prices,put)
    distances=np.linspace(.01,1.20,121)
    hit=lambda t:hits(distances,t,chart.base.mu,chart.base.p.sigma)
    raw=np.column_stack([chart.quote(x) for x in distances])
    records=[]
    with threadpool_limits(limits=1):
        for extra in ([],[.1],[.01,.1,1.]):
            sensors=np.row_stack([np.ones(len(distances)),raw]+[hit(t) for t in extra])
            records.append(dict(observed_hit_horizons=extra,held={str(t):estimate_gap(sensors,hit(t),distances)
                                for t in (.03,.2,.8)}))
        output=dict(source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    grid=[.01,1.20,121],fiber_pair_results=records,discount_inversion=probes(chart))
    args.out.write_text(json.dumps(output,indent=2)+"\n")


if __name__=="__main__":main()
