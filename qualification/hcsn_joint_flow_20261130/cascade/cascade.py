"""Finite-bin boundary feedback, independent physical avalanche and inverse tests."""
import json
from pathlib import Path

import numpy as np
from scipy.optimize import brentq, least_squares
from scipy.special import betaincinv


def cdf(x):
    t=np.clip(np.asarray(x)-.2,0.,1.)
    return t*t*(3-2*t)


def density(x):
    t=np.clip(np.asarray(x)-.2,0.,1.)
    return 6*t*(1-t)


def first_scalar(u,gain):
    # On each interval the parametric input u(x)=x-J H(x) is monotone.
    if u<=.2:return 0.
    points=[.2,1.2]
    if gain>2/3:
        v=np.sqrt(1-2/(3*gain))
        points=sorted(points+[.2+.5*(1-v),.2+.5*(1+v)])
    for a,b in zip(points,points[1:]):
        f=lambda x:x-gain*float(cdf(x))-u
        if f(a)*f(b)<=0:
            return float(cdf(brentq(f,a,b,xtol=1e-15)))
    if u+gain>=1.2:return 1.
    raise ArithmeticError('no physical root')


def network(u,W,eps=2e-15):
    u=np.atleast_2d(u);y=np.zeros_like(u)
    for _ in range(300):
        following=cdf(u+y@W.T)
        if np.abs(following-y).max()<eps:return following
        y=following
    raise ArithmeticError('require a converged physical regular-branch solution')


def intervals():
    gain=1.
    turn=.2+(1-np.sqrt(1-2/(3*gain)))/2
    ucrit=float(turn-gain*cdf(turn))
    sample=.2+betaincinv(2,2,(np.arange(100_000)+.5)/100_000)
    rows=[]
    for delta in (-.01,-.001,-.0001,-.00001,.00001,.001,.01):
        u=ucrit+delta
        mass=first_scalar(u,gain)
        den=density(u+gain*mass)
        physical_slope=float(den/(1-gain*den))
        step=abs(delta)*1e-4
        fd=(first_scalar(u+step,gain)-first_scalar(u-step,gain))/(2*step)
        n=0
        for i in range(100_001):
            m=np.searchsorted(sample,u+gain*n/len(sample),side='right')
            if m==n:break
            n=m
        unroll={}
        for stop in (8,32,128,512):
            y=j=0.
            for _ in range(stop):
                j=float(density(u+gain*y))*(1+gain*j)
                y=float(cdf(u+gain*y))
            unroll[stop]=[y,j]
        rows.append(dict(delta=delta,drive=u,physical=mass,analytic_slope=physical_slope,
            centered_slope=fd,particles=n/len(sample),particle_rounds=i,unrolled_mass_slope=unroll))
    return dict(gain=gain,fold_input=ucrit,fold_mass=float(cdf(turn)),
        limiting_jump=1-float(cdf(turn)),rows=rows)


def inverse():
    W=np.array([[.13,.07,.03],[.02,.09,.06],[.04,.04,.14]])
    results=[]
    for seed in (173,389,523,727,919):
        rng=np.random.default_rng(seed)
        u=rng.uniform(.32,.78,(240,3));train=network(u,W)
        v=rng.uniform(.27,.86,(1500,3));truth=network(v,W)
        # I - diag(h) W generates the correct local transfer of an input perturbation.
        q=u[0];y=train[0];H=np.diag(density(q+W@y));jac=np.linalg.solve(np.eye(3)-H@W,H)
        basis=np.eye(3);h=1e-6
        fd=np.stack([(network(q+h*b,W)[0]-network(q-h*b,W)[0])/(2*h) for b in basis],axis=1)
        per=[]
        for samples in (0,64,1024):
            obs=train if samples==0 else rng.binomial(samples,train)/samples
            # If finite counts hit 0 or 1, inverse CDF is still defined but censoring would alter the generative inverse.
            w=np.linalg.lstsq(obs,(.2+betaincinv(2,2,obs))-u,rcond=None)[0].T
            # Bounded optimization keeps every fitted physical map globally contractive on this benchmark.
            model=lambda a:network(u,a.reshape(3,3))-obs
            fit=least_squares(lambda a:model(a).ravel(),np.full(9,.07),
                bounds=(np.zeros(9),np.full(9,.2)),ftol=2e-12,xtol=2e-12,gtol=2e-12)
            other=fit.x.reshape(3,3)
            per.append(dict(ensemble_observations_per_context=samples,
                direct_weights=w.tolist(),iter_weights=other.tolist(),
                direct_negative_weights=int((w<0).sum()),direct_contraction_bound=float(1.5*np.abs(w).sum(1).max()),
                direct_held_rmse=float(np.mean((network(v,w)-truth)**2)**.5),
                iterative_held_rmse=float(np.mean((network(v,other)-truth)**2)**.5)))
        results.append(dict(seed=seed,train_response_rank=int(np.linalg.matrix_rank(train)),
            implicit_input_jac_max_abs=float(abs(fd-jac).max()),fits=per))
    return dict(ground_truth_weights=W.tolist(),seeds=results)


if __name__=='__main__':
    results=dict(folds=intervals(),exchange=inverse())
    here=Path(__file__).resolve().parent
    (here/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
