"""Blind direct identification of drift and physical reset from 30 terminal hit rates."""
import itertools
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq, least_squares

from spectral import DEFAULT, Observer, initial, kernels, rollout

HERE=Path(__file__).resolve().parent
DRIVES=np.array([0.,.55,-.55])
RESET_BOUNDS=(.250,.359)
WORDS_3=np.array(list(itertools.product(range(3),repeat=3)))
HIT=np.eye(13)[:,:1]
PHYS_LO=np.array([-.4,-1.4,RESET_BOUNDS[0]])
PHYS_HI=np.array([.4,.1,RESET_BOUNDS[1]])

def main():
    geom=Observer()
    start=initial(geom)[:13]
    inputs=np.random.default_rng(19875).integers(0,3,size=(400,64))
    def generator(mu):
        return expm(.25*geom.generator(mu,False))
    def matrices(theta):
        return kernels(geom,theta)[0][:,:13,:13]
    def predicted(theta):
        transitions=matrices(theta)
        return np.r_[start@transitions[:,:,0].T,rollout(WORDS_3,start,transitions,HIT)[:,0]]
    exact=predicted(DEFAULT)
    truth=rollout(inputs,start,matrices(DEFAULT),HIT)[:,0]
    def one(mu):
        return (start@generator(mu))[0]
    def direct(y):
        mus=[]
        # Each actual one-step drift lies within the envelope implied by public parameter bounds.
        for obs,drive in zip(y[:3],DRIVES):
            pair=drive*np.array([PHYS_LO[1],PHYS_HI[1]])
            low,high=PHYS_LO[0]+min(pair),PHYS_HI[0]+max(pair)
            t=np.clip(obs,one(high),one(low))
            mus.append(brentq(lambda mu:one(mu)-t,low,high,xtol=5e-15))
        drift=np.linalg.lstsq(np.stack([np.ones(3),DRIVES],axis=1),mus,rcond=None)[0]
        drift=np.clip(drift,PHYS_LO[:2],PHYS_HI[:2])
        # Releasing a cell after tick one is the only reset which can affect tick-three firing.
        low,high=RESET_BOUNDS
        base=predicted([*drift,low])[3:]
        slope=(predicted([*drift,high])[3:]-base)/(high-low)
        raw=low+np.dot(slope,y[3:]-base)/np.dot(slope,slope)
        return np.r_[drift,np.clip(raw,low,high)],bool(raw<low or raw>high)
    def iterative(y):
        def calc(theta):
            full,der=kernels(geom,theta)
            mats=full[:,:13,:13]
            ds=der[:,:,:13,:13]
            words=WORDS_3
            mass=np.tile(start,(len(words),1))
            jac=np.zeros((len(words),13,3))
            for symbol in words.T:
                dmass=np.einsum('nis,nij->njs',jac,mats[symbol],optimize=True)
                dmass+=np.einsum('ni,nsij->njs',mass,ds[symbol],optimize=True)
                mass=np.einsum('ni,nij->nj',mass,mats[symbol],optimize=True)
                jac=dmass
            obs=np.r_[start@mats[:,:,0].T,mass[:,0]]
            jacobian=np.vstack((np.einsum('i,asi->as',start,ds[:,:,:,0]),jac[:,0,:]))
            return obs-y,jacobian
        cached=[None,None]
        def get(theta):
            if cached[0] is None or not np.array_equal(theta,cached[0]):
                cached[:]=[theta.copy(),calc(theta)]
            return cached[1]
        result=least_squares(lambda x:get(x)[0],[0.,-.35,.28],jac=lambda x:get(x)[1],
            bounds=(PHYS_LO,PHYS_HI),max_nfev=80,ftol=1e-12,xtol=1e-12,gtol=1e-12)
        return result.x,int(result.nfev)
    rows=[]
    for n in (None,256,4096,65536):
        for seed in ([0] if n is None else range(94,114)):
            y=exact if n is None else np.random.default_rng(seed).binomial(n,exact)/n
            begin=time.perf_counter(); direct_theta,clipped=direct(y); direct_ms=1000*(time.perf_counter()-begin)
            begin=time.perf_counter(); fit_theta,nfev=iterative(y); fit_ms=1000*(time.perf_counter()-begin)
            row=dict(cells=n,seed=seed,reset_clipped=clipped,nfev=nfev)
            for label,theta,ms in [('direct',direct_theta,direct_ms),('iterative',fit_theta,fit_ms)]:
                pred=rollout(inputs,start,matrices(theta),HIT)[:,0]
                row[label]=dict(theta=theta.tolist(),rmse=float(np.sqrt(np.mean((pred-truth)**2))),ms=ms)
            rows.append(row)
    checksum=dict(exact_rates=exact.tolist(),teacher_theta=DEFAULT.tolist(),inputs=400,rows=rows)
    (HERE/'pulse_results.json').write_text(json.dumps(checksum,indent=2)+'\n')
    for n in (None,256,4096,65536):
        sub=[r for r in rows if r['cells']==n]
        print(n,'clipped',sum(r['reset_clipped'] for r in sub))
        for m in ('direct','iterative'):
            print(m,np.abs(np.stack([r[m]['theta'] for r in sub])-DEFAULT).mean(0),
                np.mean([r[m]['rmse'] for r in sub]),np.median([r[m]['ms'] for r in sub]))
if __name__=='__main__':
    main()
