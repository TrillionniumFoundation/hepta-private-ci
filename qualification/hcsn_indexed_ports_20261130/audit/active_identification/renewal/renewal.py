"""Recover a three-state reset mechanism using complete inter-event intervals at two drives."""
import argparse
import json
from pathlib import Path

import numpy as np

from scipy.linalg import expm


def moments(p, speed, recovery, mix):
    active_mean=(1+p)/(speed*p*p)
    active_second=2*((1+p)+p/(1-mix*p))/(speed**2*p**4)
    return active_mean+1/recovery,active_second+2*active_mean/recovery+2/recovery**2


def matrix_moments(p,speed,recovery,mix):
    a=speed*p
    near=speed*(1-mix)*p
    direct=speed*mix*p*p
    b=speed*(1-p)
    # Transient R, F, N before the next marked transition.
    k=np.array([[-recovery,recovery,0.],[0.,-a,a-direct],[0.,b,-(b+near)]])
    one=np.ones(3)
    m=np.linalg.solve(-k,one)
    second=np.linalg.solve(-k,2*m)
    return m[0],second[0],k


def estimate(m_low,m_high,second,p_low,p_high):
    g=lambda p:(1+p)/(p*p)
    with np.errstate(divide="ignore",invalid="ignore"):
        inverse_speed=(m_low-m_high)/(g(p_low)-g(p_high))
        inverse_recovery=m_high-g(p_high)*inverse_speed
        speed=1/inverse_speed;recovery=1/inverse_recovery
        active_mean=g(p_high)*inverse_speed
        active_second=second-2*active_mean*inverse_recovery-2*inverse_recovery**2
        d=.5*(speed*p_high**2)**2*active_second-(1+p_high)
        mix=1/p_high-1/d
    return speed,recovery,mix


def draw(rng,p,speed,recovery,mix,reps,n):
    loops=rng.geometric(p,size=(reps,n))
    direct=rng.binomial(1,mix,size=(reps,n))
    wait=rng.exponential(1/recovery,size=(reps,n))
    wait+=rng.gamma(loops,1/(speed*p))
    wait+=rng.gamma(loops-direct,1/(speed*(1-mix*p)))
    return wait


def suite():
    errs=[]
    for low,high in ((.15,.82),(.35,.85),(.6,.95),(.81,.84)):
        for speed,recovery in ((.12,4.),(.65,.7),(1.,1.),(3.,2.),(7.,.08)):
            for mix in (0.,.05,.25,.5,.85,1.):
                ml,sl=moments(low,speed,recovery,mix)
                mh,sh=moments(high,speed,recovery,mix)
                M,S,k=matrix_moments(high,speed,recovery,mix)
                m2,s2,_=matrix_moments(low,speed,recovery,mix)
                fit=estimate(m2,M,S,low,high)
                transform=[]
                a=speed*high;d=speed*mix*high**2;t=speed*(1+(1-mix)*high)
                constant=speed**2*high**2*(1-mix*high)
                for s in (.2,1.4,3.1):
                    formula=recovery/(s+recovery)*(constant+s*d)/(constant+t*s+s*s)
                    # Matrix expectation of discounted absorption.
                    numerical=np.linalg.solve(s*np.eye(3)-k,-k@np.ones(3))[0]
                    transform.append(abs(formula-numerical))
                errs.append([max(abs(ml-m2),abs(mh-M)),max(abs(sl-s2),abs(sh-S)),
                             abs(fit[0]-speed),abs(fit[1]-recovery),abs(fit[2]-mix),max(transform)])
    u=np.max(np.array(errs),axis=0)
    assert max(u[:2])<4e-9 and max(u[2:])<5e-9
    return dict(cases=len(errs),matrix_mean_abs=u[0],matrix_second_abs=u[1],speed_abs=u[2],
                recovery_abs=u[3],mix_abs=u[4],laplace_abs=u[5])


def one_drive():
    p=.85;speed,recovery,mix=3.,2.,.25
    m,s=moments(p,speed,recovery,mix)
    row=[]
    for lam in np.linspace(2.5,4.,1501):
        if abs(lam-speed)<.07:continue
        h=(1+p)/(lam*p*p)
        if m<=h:continue
        r=1/(m-h)
        d=.5*lam*lam*p**4*(s-2*h/r-2/(r*r))-(1+p)
        if d<=0:continue
        k=1/p-1/d
        if .01<k<.99 and abs(k-mix)>.07:
            m2,s2=moments(p,lam,r,k);row=[lam,r,k,m2,s2];break
    assert row and abs(row[3]-m)<1e-12 and abs(row[4]-s)<1e-12
    return dict(drive=p,first=[speed,recovery,mix,m,s],alternative=row)


def run():
    sizes=(250,2500,25000);reps=512;low,high=.35,.85
    rng=np.random.default_rng(2026113053)
    data=[]
    # Each 16-replicate batch preserves the prespecified within-replicate prefixes.
    for mix in (.25,.5):
        samples={n:[] for n in sizes}
        for j in range(0,reps,16):
            lo=draw(rng,low,3.,2.,mix,16,max(sizes))
            hi=draw(rng,high,3.,2.,mix,16,max(sizes))
            for n in sizes:
                x=lo[:,:n].mean(1);y=hi[:,:n].mean(1);z=(hi[:,:n]**2).mean(1)
                samples[n].append(np.stack(estimate(x,y,z,low,high),axis=1))
        summaries=[]
        for n,blocks in samples.items():
            a=np.concatenate(blocks)
            ok=np.all(np.isfinite(a),axis=1)&(a[:,0]>0)&(a[:,1]>0)
            values=a[ok,2]
            summaries.append(dict(intervals_per_drive=n,valid_rate_fraction=float(ok.mean()),
                 conditional_mix_quantiles=np.quantile(values,[.025,.5,.975]).tolist(),
                 conditional_mix_rmse=float(np.sqrt(np.mean((values-mix)**2))),
                 in_unit_interval_fraction=float((ok&(a[:,2]>=0)&(a[:,2]<=1)).mean()),
                 median_rates=np.median(a[ok,:2],axis=0).tolist()))
        misses=[]
        for q in (1.,.95,.85):
            ml,_=moments(low,3.,2.,mix);mh,sh=moments(high,3.,2.,mix)
            kfit=estimate(ml/q,mh/q,sh/q+2*(1-q)*mh**2/q**2,low,high)
            misses.append(dict(detection_probability=q,apparent_speed=kfit[0],apparent_recovery=kfit[1],apparent_mix=kfit[2]))
        data.append(dict(true_mix=mix,moments=[moments(p,3.,2.,mix) for p in (low,high)],trials=summaries,
                         independent_detection_diagnostic=misses))
    return dict(verification=suite(),one_drive_counterexample=one_drive(),drives=[low,high],
                speed=3.,recovery=2.,seed=2026113053,replicates=reps,results=data)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);args=p.parse_args()
    result=run()
    with args.output.open("x") as stream:
        json.dump(result,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write("\n")
