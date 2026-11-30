"""Exact exponential-family drift estimation at fixed learned finance variance with four-dimensional Newton."""
import argparse
import json
import math
from pathlib import Path
import time
import numpy as np
from scipy.integrate import quad_vec
from scipy.special import ndtr
from endpoint_likelihood import LO,HI,ARMS,LOG2PI,bridge,contract_grid,prepare,score
from full_price_force import module


def numerical_moments(z,L,mu,h):
    """Independent Gaussian quadrature of mass and two unnormalized displacement moments."""
    sd=np.sqrt(h)
    def integrand(t):
        d=mu*h+sd*t
        w=z+d
        ratio=bridge(np.array([z]),np.array([w]),np.array([L]),h,5)[0]
        q=np.exp(-.5*t*t)*ratio/np.sqrt(2*np.pi)
        return q*np.array([1.,d,d*d])
    low=max(-15.,(-z-mu*h)/sd);high=min(15.,(L-z-mu*h)/sd)
    q=quad_vec(integrand,low,high,epsabs=2e-14,epsrel=2e-13)[0]
    return q[0],q[1]/q[0],q[2]/q[0]-(q[1]/q[0])**2


def moments(z,L,mu,h):
    # Exactly integrable one-wall raw moments plus a negligible remote-wall term
    # in the registered support. A general double-wall integral is used otherwise.
    sd=np.sqrt(h)
    if not np.all(L>0):raise ValueError('empty box')
    E=mu*h
    V=np.full_like(z,float(h));S=np.ones_like(z)
    distance=np.minimum(z,L-z)
    narrow=(L/sd<=42)|(abs(mu)*sd>=3)|(distance<1e-6*sd)
    near=(~narrow)&(distance/sd<=14+np.abs(mu)*sd)
    if np.any(near):
        d=distance[near]
        sign=np.where(z[near]<L[near]/2,1.,-1.)
        dr=sign*mu[near]
        def remain(c):
            t=(d+c)/sd
            prob=ndtr(t)
            pdf=np.exp(-.5*t*t)/np.sqrt(2*np.pi)
            return np.array([prob,c*prob+sd*pdf,(c*c+h)*prob+sd*(c-d)*pdf])
        raw=remain(dr*h)-np.exp(-2*dr*d)*remain(dr*h-2*d)
        S[near]=raw[0]
        E[near]=sign*raw[1]/raw[0]
        V[near]=raw[2]/raw[0]-(raw[1]/raw[0])**2
    for ix in np.flatnonzero(narrow):
        S[ix],E[ix],V[ix]=numerical_moments(z[ix],L[ix],mu[ix],h)
    assert S.min()>0 and V.min()>0
    return S,E,V


def inputs(raw,curves,m):
    zf,bf,cap=curves
    start,end,ii,si=raw.T
    ok=(start>LO)&(start<HI)&(end>LO)&(end<HI)
    start,end,ii,si=start[ok],end[ok],ii[ok],si[ok]
    i=ii/10;s=-1+(si+.5)/2
    g=np.exp(m['params'][0]+m['params'][1]*i+m['params'][2]*s)
    root=np.sqrt(g);z=zf(start)/root;w=zf(end)/root
    phi=np.c_[np.ones(len(z)),i,s,i*s]
    return dict(z=z,w=w,L=cap/root,d=w-z,phi=phi,v=g*bf(end))


def combined(data,h):
    z={k:np.concatenate([r[k] for r in data.values()],axis=0) for k in next(iter(data.values()))}
    weights=np.concatenate([np.full(len(r['z']),1/len(data)/len(r['z'])) for r in data.values()])
    z['weights']=weights
    return z


def objective(theta,g,h):
    w=g['weights'];phi=g['phi'];mu=phi@theta
    S,E,V=moments(g['z'],g['L'],mu,h)
    value=float(w@(.5*h*mu*mu-mu*g['d']+np.log(S)))
    grad=(w*(E-g['d']))@phi
    hess=phi.T@((w*V)[:,None]*phi)
    return value,grad,hess


def fit(theta,g,h):
    start=time.perf_counter()
    iters=[]
    for _ in range(30):
        val,grad,H=objective(theta,g,h)
        eig=np.linalg.eigvalsh(H)
        iters.append(dict(partial_nll=val,max_gradient=float(abs(grad).max()),min_eig=float(eig[0])))
        if abs(grad).max()<2e-10:break
        step=np.linalg.solve(H,grad)
        directional=float(grad@step)
        fraction=1.
        for _ in range(25):
            candidate=theta-fraction*step
            value,_,_=objective(candidate,g,h)
            if value<=val-1e-4*fraction*directional+1e-15:break
            fraction*=.5
        else:raise ValueError('line search failed')
        theta=candidate
    assert iters[-1]['max_gradient']<5e-9
    return dict(theta=theta.tolist(),history=iters,seconds=time.perf_counter()-start)


def evaluate(theta,g,h):
    mu=g['phi']@theta
    S,_,_=moments(g['z'],g['L'],mu,h)
    R=bridge(g['z'],g['w'],g['L'],h,3)
    nll=.5*(LOG2PI+np.log(h*g['v'])+(g['d']-h*mu)**2/h)-np.log(R)+np.log(S)
    return float(nll.mean())


def data(path):
    rec=json.loads((path/'endpoint_receipt.json').read_text())
    out={}
    for d in rec:
        k=str(d['donor'])
        with np.load(path/(k+'.npz')) as z:out[k]={a:z[a] for a in z.files}
    return out


def diff(a,b):
    delta=np.array(a)-np.array(b)
    draws=np.random.default_rng(813081).integers(0,len(delta),size=(4000,len(delta)))
    return dict(mean=float(delta.mean()),ci95=np.quantile(delta[draws].mean(1),[.025,.975]).tolist())


def main():
    ap=argparse.ArgumentParser()
    for k in ['train','held','pricing','pde-component','frozen','output']:ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args()
    tr=data(a.train);he=data(a.held)
    assert not set(tr)&set(he)
    pde=module('price_curves_for_convex_estimator',a.pde_component)
    grid=contract_grid(pde,pde.reference(a.pricing),2048)
    fits=json.loads(a.frozen.read_text())
    checks=[]
    for L,z,mu,h in [(85,.02,.3,1),(85,83.95,-.4,2),(200,120,.6,5),(3.5,.3,.2,1)]:
        analytic=moments(np.array([z],float),np.array([L],float),np.array([mu],float),h)
        num=np.array(numerical_moments(z,L,mu,h))
        checks.append(float(np.max(abs(np.ravel(analytic)-num))))
    assert max(checks)<2e-10
    out={}
    all_dir=[];all_hess=[];all_forward=[]
    for lag in [1,2,5]:
        results={};perf={}
        for key in ARMS:
            m=fits[str(lag)]['arms'][key]
            curves=prepare(grid,m)
            train={d:inputs(p[str(lag)],curves,m) for d,p in tr.items()}
            held={d:inputs(p[str(lag)],curves,m) for d,p in he.items()}
            g=combined(train,lag);phi=g['phi'];w=g['weights']
            # Exact unconstrained Gaussian-chart regression if survival selection is ignored.
            naive=np.linalg.solve(phi.T@((lag*w)[:,None]*phi),phi.T@(w*g['d']))
            old=np.array(m['drift'])
            new=fit(old.copy(),g,lag)
            zero=fit(np.zeros(4),g,lag)
            between=float(np.max(abs(np.array(new['theta'])-zero['theta'])))
            assert between<1e-7
            t=old.copy()
            direction=np.array([.31,-.44,.21,.5]);direction/=np.linalg.norm(direction)
            hh=1e-5
            val1,gr,H=objective(t,g,lag)
            vplus,gplus,_=objective(t+hh*direction,g,lag)
            vminus,gminus,_=objective(t-hh*direction,g,lag)
            all_dir.append(abs((vplus-vminus)/(2*hh)-gr@direction))
            all_hess.append(float(np.max(abs((gplus-gminus)/(2*hh)-H@direction))))
            conditions={'previous':old,'unselected_wls':naive,'conditioned_newton':np.array(new['theta'])}
            values={which:dict(train={d:evaluate(par,tg,lag) for d,tg in train.items()},
                               held={d:evaluate(par,pp,lag) for d,pp in held.items()})
                    for which,par in conditions.items()}
            # Check both the original and the updated score against the full two-wall image implementation.
            sample=next(iter(held));raw=he[sample][str(lag)]
            for which in ['previous','conditioned_newton']:
                par=conditions[which];m2={**m,'drift':par.tolist()}
                ok=(raw[:,0]>LO)&(raw[:,0]<HI)&(raw[:,1]>LO)&(raw[:,1]<HI)
                reference=score(raw[ok],lag,m2,curves,3)['conditional_exact']
                all_forward.append(abs(reference-values[which]['held'][sample]))
            results[key]=dict(wls=naive.tolist(),newton=new,zero_iterations=len(zero['history'])-1,
                              max_theta_two_starts=between,values=values)
            perf[key]={k:dict(train=float(np.mean(list(v['train'].values()))),
                              held=float(np.mean(list(v['held'].values())))) for k,v in values.items()}
        ablation={}
        for which in ['previous','unselected_wls','conditioned_newton']:
            full=list(results['full']['values'][which]['held'].values())
            ablation[which]={k:diff(full,list(results[k]['values'][which]['held'].values())) for k in ARMS[1:]}
        out[str(lag)]=dict(arms=results,macro=perf,held_ablations=ablation)
        print(lag,perf['full'],ablation['conditioned_newton'],flush=True)
    report=dict(by_lag=out,moment_quad_max=max(checks),directional_max=float(max(all_dir)),
                hessian_direction_max=float(max(all_hess)),full_image_nll_max=float(max(all_forward)))
    assert report['directional_max']<2e-7 and report['hessian_direction_max']<2e-7 and max(all_forward)<1e-7
    a.output.write_text(json.dumps(report,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
