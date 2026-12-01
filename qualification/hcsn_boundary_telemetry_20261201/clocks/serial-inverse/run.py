"""Tests of passive recovery, active direct learning and terminal-only sampling."""
from collections import Counter
from math import comb,prod
import hashlib
import json
from pathlib import Path
import numpy as np
from serial import DX,ETA,S,Infeasible,censored_mass_bounds,decode,discounted_samples,exponent,f,interventions,population,raw_moments,reconstruct,terminal_times

def masks(k):
    return {'singleton':np.eye(k),'complement':np.ones((k,k))-np.eye(k)} if k>1 else {'singleton':np.eye(1)}

def exact():
    rng=np.random.default_rng(2704301)
    rows=[]
    for k in [1,2,3,5,9]:
        u=rng.uniform(.1,.7,k);w=rng.choice([-.6,0.,.2,.55],size=k);sigma=rng.uniform(.12,.4,k)
        for arm,M in masks(k).items():
            h=population(u,w,sigma,M)
            recovery=decode(h,M)
            error=float(np.max(abs(np.array(recovery)-[u,w,sigma])))
            assert error<1e-11
            rows.append(dict(k=k,mask=arm,arms=2*k+1,condition=np.linalg.cond(M),max_error=error))
    clocks=np.linspace(.03,3.,31)
    w=np.array([.4,.7,-1.1]);u=np.ones(3)
    sign=float(max(abs(exponent(u,w,clocks)-exponent(u,-w,clocks))))
    a=exponent(np.array([.65]),np.array([.3]),clocks)
    split=float(max(abs(a-exponent(np.array([.2,.45]),np.array([.3,.3]),clocks))))
    u=np.array([.3,.6,.8]);w=np.array([-.2,.2,.8])
    m=raw_moments(u,w,.2,4)
    z,weights,co=reconstruct(m,2,.2)
    assert np.max(abs(z-[.2,.8]))<1e-12 and np.max(abs(weights-[.9,.8]))<1e-12
    close=[]
    for gap in [.3,.03,.003,.0003]:
        observed=raw_moments(np.array([.6,.7]),np.array([.3,.3+gap]),.3,4)
        _,_,condition=reconstruct(observed,2,.3)
        close.append(dict(abs_drift_gap=gap,moment_hankel_condition=condition))
    # Three indistinguishable arms at arbitrary discounts for an identical mask and duplicate rates.
    ua=np.array([.2,.6]);ub=np.array([.35,.45]);w=np.array([.2,.2]);s=np.array([.23,.23])
    M=np.ones((1,2))
    deficiency=float(np.max(abs(population(ua,w,s,M)-population(ub,w,s,M))))
    assert max(split,sign,deficiency)<1e-12
    return dict(direct_inverse=rows,split_error=split,signed_assignment_error=sign,common_mask_alias_error=deficiency,
        passive_group_abs_drift=z.tolist(),passive_group_distance=weights.tolist(),hankel_condition=float(co),close_roots=close)

def summarize(seq):
    arr=np.array(seq)
    if not len(arr):return None
    return dict(median=np.median(arr,axis=0).tolist(),q90=np.quantile(arr,.9,axis=0).tolist())

def evaluate_samples(case,w,nrep,seed):
    u=np.array([.48,.62,.55]);sigma=np.array([.23,.35,.18]);r=np.random.default_rng(seed)
    budgets=[512,4096,32768]
    horizons=[3.,12.,48.,np.inf]
    results={}
    for name,M in masks(len(w)).items():
        expected=population(u,w,sigma,M)
        # No fitting on hidden stagewise quantities; the theoretical curve is only for evaluation.
        configs=list(interventions(u,w,sigma,M))
        rows={(n,h):dict(errors=[],gate=Counter(),event_fraction=[]) for n in budgets for h in horizons}
        for rep in range(nrep):
            samples=np.array([terminal_times(r,x,v,budgets[-1]) for x,v in configs])
            for h in horizons:
                term=np.array([discounted_samples(a,h) for a in samples])
                for n in budgets:
                    row=rows[n,h]
                    freq=float(np.mean(np.isfinite(samples[0,:n])&(samples[0,:n]<=h)))
                    row['event_fraction'].append(freq)
                    mean=term[:,:n].mean(1)
                    with np.errstate(divide='ignore'): H=-np.log(mean)
                    try:
                        a,v,s=decode(H,M)
                    except Infeasible as e:
                        row['gate'][str(e)]+=1;continue
                    Htest=exponent(a,v,[.55])[0]
                    Q=[np.sqrt(np.mean((a*s-u*sigma)**2)),np.sqrt(np.mean(((v*s)-(w*sigma))**2)),
                       np.sqrt(np.mean((s-sigma)**2)),abs(np.exp(-Htest)-np.exp(-exponent(u,w,[.55])[0]))]
                    row['errors'].append(Q)
        for (n,h),row in rows.items():
            key=f'{name}/n{n}/H{h:g}'
            results[key]=dict(replicates=nrep,per_arm_paths=n,probe_arms=len(configs),mask=name,
                horizon=str(h),successes=len(row['errors']),failures=dict(row['gate']),
                mean_base_event_fraction=float(np.mean(row['event_fraction'])),errors=summarize(row['errors']))
        results[name+'_exact_censoring']={}
        for h in horizons[:-1]:
            bounds=np.array([censored_mass_bounds(x,v,h) for x,v in configs])
            mean=bounds.mean(1)
            with np.errstate(divide='ignore'):H=-np.log(mean)
            try:
                a,v,s=decode(H,M)
                recovery={'x':(a*s).tolist(),'mu':(v*s).tolist(),'sigma':s.tolist(),
                    'max_abs_parameter_error':float(np.max(abs(np.array([a*s,v*s,s])-np.array([u*sigma,w*sigma,sigma]))))}
            except Infeasible as e:
                recovery={'infeasible':str(e)}
            results[name+'_exact_censoring'][str(h)]=dict(discount_mass_max_bracket_width=float(np.max(bounds[:,1]-bounds[:,0])),
                base_excess_negative_log_transform_interval=[
                    [max(0.,-np.log(bounds[0,1,j])-expected[0,j]),max(0.,-np.log(bounds[0,0,j])-expected[0,j])] for j in (0,1)],
                mid_enclosure_idealized_fit=recovery)
    return results

def passive_sampled():
    u=np.array([.48,.62,.55]);w=np.array([.20,.20,-.65]);s0=.25
    rng=np.random.default_rng(2704304)
    table=[]
    for n in [512,4096,32768]:
        failures=Counter();errs=[]
        for rep in range(36):
            time=terminal_times(rng,u,w,n)
            t=time[np.isfinite(time)]
            deriv=[(-1)**j*np.sum(np.exp(-s0*t+j*np.log(t)))/n for j in range(5)]
            h=[];m=[]
            for k in range(4):
                nxt=(-deriv[k+1]-sum(comb(k,l)*deriv[l]*h[k-l] for l in range(1,k+1)))/deriv[0]
                h.append(nxt);m.append((-1)**k*nxt/prod(range(1,2*k,2)))
            try:roots,weights,_=reconstruct(np.array(m),2,s0)
            except Infeasible as e:
                failures[str(e)]+=1;continue
            if min(weights)<=0:
                failures['nonpositive_passive_amplitude']+=1;continue
            errs.append([np.max(abs(roots-[.2,.65])),np.max(abs(weights-[1.10,.55]))])
        table.append(dict(n=n,reps=36,success=len(errs),failures=dict(failures),errors=summarize(errs)))
    return table

if __name__=='__main__':
    out={'protocol_sha256':hashlib.sha256(Path(__file__).with_name('PROTOCOL.md').read_bytes()).hexdigest(),
        'analytic':exact(),'passive_sampled':passive_sampled(),'active_metrics':['physical_log_gap_RMSE','physical_drift_RMSE','volatility_RMSE','held_discount_mass_abs_error'],
        'mixed':evaluate_samples('mixed',np.array([.20,.20,-.35]),36,2704302),
        'rare':evaluate_samples('rare',np.array([.90,.90,.80]),36,2704303)}
    print(json.dumps(out,indent=2,allow_nan=False))
