"""Can four constant drives recover unknown independent thinning of a marked reset process?"""
import argparse
import json
from pathlib import Path

import numpy as np

from renewal import moments


P=np.array([.25,.45,.65,.85])
GRID=np.linspace(0.,1.,201)


def observed(p,speed,recovery,mix,q):
    m,s=moments(p,speed,recovery,mix)
    return m/q, s/q+2*(1-q)*m*m/(q*q)


def transformations(mean,second,p):
    # Rows are independent experiments. Each column is one fixed drive.
    g=(1+p)/(p*p)
    slope=(mean@(g-g.mean()))/np.sum((g-g.mean())**2)
    intercept=mean.mean(axis=1)-g.mean()*slope
    eta=intercept/slope
    v=p[None,:]**2*(second-2*mean**2)/(2*slope[:,None]**2)
    return slope,intercept,eta,v


def fit(mean,second,p):
    slope,intercept,eta,v=transformations(mean,second,p)
    d2=np.diff(v,2,axis=1)
    denominator=p[3]*d2[:,1]-p[0]*d2[:,0]
    with np.errstate(divide="ignore",invalid="ignore"):
        direct=(d2[:,1]-d2[:,0])/denominator
        is_linear=np.max(np.abs(d2),axis=1)<2e-12*np.maximum(1.,np.max(abs(v),axis=1))
        direct=np.where(is_linear,0.,direct)
        f=direct[:,None]/(1-direct[:,None]*p)-1-eta[:,None]*(1+p)
        qdir=np.sum(f*v,axis=1)/np.sum(f*f,axis=1)
    fgrid=GRID[None,:,None]/(1-GRID[None,:,None]*p[None,None,:])-1-eta[:,None,None]*(1+p[None,None,:])
    qgrid=np.clip(np.sum(fgrid*v[:,None,:],axis=2)/np.sum(fgrid**2,axis=2),0.,1.)
    loss=np.sum((qgrid[:,:,None]*fgrid-v[:,None,:])**2,axis=2)
    idx=np.argmin(loss,axis=1)
    return slope,intercept,direct,qdir,GRID[idx],qgrid[np.arange(len(idx)),idx]


def hidden_group(rng,p,speed,recovery,mix,q,rows,n):
    cycles=rng.geometric(q,size=(rows,n))
    visits=cycles+rng.negative_binomial(cycles,p)
    direct=rng.binomial(cycles,mix)
    seconds=rng.gamma(cycles,1/recovery)
    seconds+=rng.gamma(visits,1/(speed*p))
    seconds+=rng.gamma(visits-direct,1/(speed*(1-mix*p)))
    return seconds


def exact_suite():
    errors=[]
    for p in (P,np.array([.14,.34,.54,.74])):
        for speed,recovery in ((.8,2.),(3.,2.),(1.,1.),(4.,.3)):
            for mix in (0.,.10,.25,.5,.85,1.):
                for q in (.55,.85,1.):
                    m,s=observed(p,speed,recovery,mix,q)
                    x,a,k,qhat,kg,qg=fit(m[None,:],s[None,:],p)
                    errors.append([abs(k[0]-mix),abs(qhat[0]-q),abs(1/(x[0]*qhat[0])-speed),abs(1/(a[0]*qhat[0])-recovery),
                                   abs(kg[0]-mix),abs(qg[0]-q)])
    u=np.max(np.array(errors),axis=0)
    assert max(u)<2e-5
    return dict(cases=len(errors),max_direct_mix_error=u[0],max_direct_detection_error=u[1],
                max_direct_speed_error=u[2],max_direct_recovery_error=u[3],grid_mix_error=u[4],grid_detection_error=u[5])


def run():
    rng=np.random.default_rng(2026113054);sizes=(250,2500,25000);reps=256;records=[]
    for mix in (.25,.5):
        samples={n:[] for n in sizes};q=.85
        for start in range(0,reps,8):
            groups=[hidden_group(rng,p,3.,2.,mix,q,8,max(sizes)) for p in P]
            for n in sizes:
                m=np.stack([g[:,:n].mean(axis=1) for g in groups],axis=1)
                s=np.stack([(g[:,:n]**2).mean(axis=1) for g in groups],axis=1)
                samples[n].append(np.stack(fit(m,s,P),axis=1))
        rounds=[]
        for n,rows in samples.items():
            a=np.concatenate(rows);positive=(a[:,0]>0)&(a[:,1]>0);details={}
            for key,i in (("explicit",2),("constrained",4)):
                k,qhat=a[:,i],a[:,i+1];valid=positive&np.isfinite(k)&np.isfinite(qhat)
                ka=k[valid];qa=qhat[valid]
                details[key]=dict(finite_positive_rate_fraction=float(valid.mean()),legal_both_fraction=float((valid&(k>=0)&(k<=1)&(qhat>0)&(qhat<=1)).mean()),
                       mix_quantiles=np.quantile(ka,[.025,.5,.975]).tolist(),q_quantiles=np.quantile(qa,[.025,.5,.975]).tolist(),
                       mix_rmse=float(np.sqrt(np.mean((ka-mix)**2))),q_rmse=float(np.sqrt(np.mean((qa-q)**2))),
                       endpoint_mix_fraction=float((valid&((k==0)|(k==1))).mean()),endpoint_q_fraction=float((valid&((qhat==0)|(qhat==1))).mean()))
            rounds.append(dict(visible_intervals_per_drive=n,**details))
        q_shift=np.array([.85,.82,.78,.75])
        m,s=observed(P,3.,2.,mix,q_shift)
        _,_,khat,qhat,kg,qg=fit(m[None,:],s[None,:],P)
        records.append(dict(mix=mix,detection=q,trials=rounds,varying_detection_population=dict(actual=q_shift.tolist(),explicit=[khat[0],qhat[0]],constrained=[kg[0],qg[0]])))
    return dict(verification=exact_suite(),drives=P.tolist(),speed=3.,recovery=2.,replicates=reps,seed=2026113054,results=records)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);args=p.parse_args()
    r=run()
    with args.output.open("x") as f:
        json.dump(r,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
