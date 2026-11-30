"""Construct a constrained single-stream observer from exposed moments and future emitted walls."""
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import linprog, minimize

from observer import Observer
from replay import ScalarCell


HERE=Path(__file__).resolve().parent
PROBES=np.array([-.75,-.375,-.125,.125,.375,.75])


def center_point(a, target):
    n=a.shape[1]
    # Maximize minimum mass of all bins; the same routine needs only exposed moments.
    out=linprog(np.r_[np.zeros(n),-1.],A_eq=np.column_stack([a,np.zeros(a.shape[0])]),
                b_eq=target,A_ub=np.column_stack([-np.eye(n),np.ones(n)]),b_ub=np.zeros(n),
                bounds=(0,None),method='highs')
    assert out.success
    return out.x[:-1]


def flux(model,p,f):
    e=p@model.quote
    center=p@model.x/p.sum()
    out=[]
    for s in PROBES:
        drift=(model.base-.7*s+model.gain*(np.tanh(e[0]/20)*(.30-center)-np.tanh(e[1]/20))
               -np.log1p(model.g*s)/.25)
        out.append(float(p@expm(.25*model.generator(drift,False))[1:,0]))
    return np.array(out)


def update(j,r,z0,p,n_basis,penalty):
    # Whiten the quadratic model so even tiny regularized singular values are
    # handled by a fixed-dimensional Euclidean projection on positivity constraints.
    u,s,v=np.linalg.svd(j,full_matrices=False)
    scale=np.hypot(s,penalty)
    desired=(s*(u.T@r)-penalty**2*(v@z0))/scale
    norm=max(1e-14,np.linalg.norm(desired))
    basis=(n_basis@v.T)*(norm/scale)
    target=desired/norm
    if np.min(p+basis@target)>=-1e-14:
        return basis@target
    # Normalize each constraint without changing its feasible set.
    row=np.linalg.norm(basis,axis=1).clip(1e-30)
    mat=basis/row[:,None];offset=p/row
    c={'type':'ineq','fun':lambda v:mat@v+offset,'jac':lambda v:mat}
    sol=minimize(lambda v:(.5*np.dot(v-target,v-target),v-target),np.zeros_like(target),
                 method='SLSQP',jac=True,constraints=[c],options=dict(maxiter=100,ftol=1e-13))
    if not sol.success and np.min(mat@sol.x+offset)<-1e-10:
        raise RuntimeError(sol.message)
    return basis@sol.x


def estimate(model, initial, f, mark, observed, noise):
    p=initial.copy()
    history=[]
    penalty=max(1e-12,noise*np.sqrt(len(observed))/.10)
    for it in range(15):
        pred,j=model.output(p,f,mark,'zero_stream',True)
        r=observed-pred
        z0=model.subspace.T@(p-initial)
        old=r@r+penalty**2*np.dot(z0,z0)
        delta=update(j,r,z0,p,model.subspace,penalty)
        for k in range(20):
            trial=p+delta/(2**k)
            if np.min(trial) < -1e-11:continue
            residual=observed-model.output(trial,f,mark,'zero_stream',False)[0]
            objective=residual@residual+penalty**2*np.dot(trial-initial,trial-initial)
            if objective<=old:break
        else:break
        history.append(float(np.linalg.norm(residual)))
        if np.linalg.norm(trial-p)<1e-10:break
        p=trial
    return p,history


def main():
    rows=[]
    model=Observer()
    a=np.vstack([np.ones(12),model.x,model.quote.T])
    for record in json.loads((HERE/'raw_replay.json').read_text()):
        for side,raw in enumerate(record['raw_histories']):
            cell=ScalarCell()
            for v in raw:cell.step(v)
            # Generate data with sparse exponential-action replay, independent of the fitted model.
            true=cell.p.copy();f=cell.f;mark=cell.mark
            center=cell.p@cell.grid/cell.p.sum()
            target=np.r_[1-cell.f,(1-cell.f)*center,cell.q]
            y=[]
            for _ in range(32):
                cell.step(0.)
                y.append(cell.mark)
            y=np.array(y)
            init=center_point(a,target)
            direction=np.random.default_rng(1289).normal(size=len(y))
            direction/=np.sqrt(np.mean(direction**2))
            expected=flux(model,true,f)
            for noise in (None,0.,1e-8,1e-6,1e-4):
                obs=y+(noise or 0)*direction
                if noise is None:p,norms=init,[]
                else:p,norms=estimate(model,init,f,mark,obs,noise)
                trial=flux(model,p,f)
                previous=flux(model,init,f)
                assert np.min(p)>-2e-10 and np.max(abs(a@p-target))<1e-8
                rows.append(dict(seed=record['seed'],side=side,noise=noise,
                    iterations=len(norms),state_l2_error=float(np.linalg.norm(p-true)),
                    baseline_l2_error=float(np.linalg.norm(init-true)),
                    six_flux_max_error=float(np.max(abs(expected-trial))),
                    baseline_flux_max_error=float(np.max(abs(previous-expected))),
                    mark_l2_error=float(np.linalg.norm(model.output(p,f,mark,'zero_stream',False)[0]-obs)),
                    estimates=p.tolist(),expected_flux=expected.tolist(),predicted_flux=trial.tolist()))
    (HERE/'estimator.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
    for noise in (None,0.,1e-8,1e-6,1e-4):
        group=[r for r in rows if r['noise']==noise]
        for k in ('state_l2_error','six_flux_max_error','mark_l2_error'):
            vals=[r[k] for r in group]
            print(noise,k,min(vals),max(vals))


if __name__=='__main__':
    main()
