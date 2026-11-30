"""Convex fixed-variance first-passage fit with observed crossings and administrative censoring."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline
from scipy.special import log_ndtr
from full_price_force import module

PERIOD=20.
LOG2PI=np.log(2*np.pi)
ARMS=('full','drop_E','drop_P')


def law(d,t,mu):
    sd=np.sqrt(t)
    a=(d+mu*t)/sd;b=(-d+mu*t)/sd
    ll=log_ndtr(a);img=-2*mu*d+log_ndtr(b)
    delta=np.minimum(-1e-16,img-ll)
    log_survival=ll+np.log(-np.expm1(delta))
    log_hit=np.minimum(0.,np.logaddexp(log_ndtr(-a),img))
    G=2*d*np.exp(img-log_survival)
    mills=np.exp(-.5*b*b-.5*LOG2PI-log_ndtr(b))
    curv=G*(G+2*d-sd*mills)
    if curv.min() < -1e-5 or (curv-t).max()>1e-5:raise ValueError('survival curvature failed')
    return log_survival,log_hit,-G,np.maximum(0.,curv)


def pieces(theta,g,glm):
    x=g['design'];eta=x@theta;t=g['t'];ev=g['event']
    if glm:
        lam=np.exp(np.clip(eta,-745,150))
        risk=lam*t
        obs=risk-ev*eta
        return obs,risk-ev,risk
    d=g['d']
    ls,_,gc,hc=law(d,t,eta)
    density=.5*(LOG2PI+3*np.log(t)) - np.log(d)+.5*(d+eta*t)**2/t
    return np.where(ev,density,-ls),np.where(ev,d+eta*t,gc),np.where(ev,t,hc)


def object_(theta,g,glm):
    n,s,H=pieces(theta,g,glm)
    w=g['weights'];X=g['design']
    return float(w@n),(w*s)@X,X.T@((w*H)[:,None]*X)


def optimize(g,initial,glm):
    theta=np.array(initial,float)
    history=[]
    for step in range(100):
        o,grad,H=object_(theta,g,glm)
        eig=np.linalg.eigvalsh(H)
        history.append([float(o),float(abs(grad).max()),float(eig[0])])
        if abs(grad).max()<2e-9:break
        if eig[0]<=0:raise ValueError('rank deficient convex observed design')
        d=np.linalg.solve(H,grad)
        for k in range(40):
            f=2.**(-k);candidate=theta-f*d
            try:oo=object_(candidate,g,glm)[0]
            except (ValueError,OverflowError):continue
            if np.isfinite(oo) and oo<=o-1e-4*f*(d@grad)+1e-14:break
        else:raise ValueError('Newton line search')
        theta=candidate
    if history[-1][1]>1e-7:raise ValueError(('nonconverged',history[-1]))
    direc=np.linspace(.2,.8,len(theta));direc/=np.linalg.norm(direc);h=1e-5
    _,g0,H=object_(theta,g,glm)
    vp,gp,_=object_(theta+h*direc,g,glm);vm,gm,_=object_(theta-h*direc,g,glm)
    return dict(theta=theta.tolist(),history=history,
                directional_error=float(abs((vp-vm)/(2*h)-g0@direc)),
                hessian_error=float(np.max(abs((gp-gm)/(2*h)-H@direc))))


def curve(pde,price,threshold,m,n=2048):
    lower=(threshold-40)/20.
    xx=np.linspace(lower,2.25,n+1)
    e,_,p,_=pde.financial(price,np.r_[xx,1.])
    weights=np.array(m['weights_constant_E_P'])
    B=weights[0]+weights[1]*e[:-1]/e[-1]+weights[2]*p[:-1]/p[-1]
    assert (B>0).all()
    dz=B**-.5;q=cumulative_simpson(dz,x=xx,initial=0)
    return CubicHermiteSpline(xx,q,dz)


def cell(raw,threshold,m,coord,glm):
    a=np.array(raw,float)
    x,i,s,t,e,off,_=a.T
    q=x-1.
    phi=np.c_[np.ones(len(x)),i,s,i*s]
    if glm:
        phi=np.c_[phi,q,q*q];d=np.ones(len(q))
    else:
        scale=np.exp(m['params'][0]+m['params'][1]*i+m['params'][2]*s)
        d=coord(x)/np.sqrt(scale)
        assert np.min(d)>0
    return dict(design=phi,t=t,event=e.astype(bool),d=d,official=off>0)


def pooled(dd):
    g={k:np.concatenate([v[k] for v in dd.values()],axis=0) for k in next(iter(dd.values()))}
    g['weights']=np.concatenate([np.full(len(v['t']),1/len(dd)/len(v['t'])) for v in dd.values()])
    return g


def metrics(g,theta,glm):
    joint,_,_=pieces(theta,g,glm)
    eta=g['design']@theta
    if glm:
        logS=-PERIOD*np.exp(np.clip(eta,-745,150))
        logF=np.log(-np.expm1(logS))
    else:
        logS,logF,_,_=law(g['d'],np.full(len(eta),PERIOD),eta)
    ev=g['event'];off=g['official'];F=np.exp(logF)
    return dict(windows=len(ev),events=int(ev.sum()),official=int(off.sum()),both=int((off&ev).sum()),
                predicted_events=float(F.sum()),joint_nll=float(joint.mean()),
                binary_nll=float(np.mean(np.where(ev,-logF,-logS))),brier=float(np.mean((ev-F)**2)),
                mean_observed=float(ev.mean()),mean_predicted=float(np.mean(F)))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','membrane','data','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path)
    ap.add_argument('--target',choices=['crossing','official'],default='crossing')
    a=ap.parse_args()
    pde=module('full_contract_landmark',a.pde_component);price=pde.reference(a.pricing)
    pris=json.loads(a.prices.read_text())['1']['arms']
    membrane=json.loads(a.membrane.read_text())['by_lag']['1']['arms']
    records=json.loads(a.data.read_text())
    if a.frozen:params=json.loads(a.frozen.read_text())
    out={}
    for threshold in ([40] if a.target=='official' else [40,45]):
        tag=str(threshold)
        arms={}
        for key in [*ARMS,'glm']+(['glm4'] if a.target=='official' else []):
            is_glm=key.startswith('glm')
            m=None if is_glm else pris[key]
            coords=None if is_glm else curve(pde,price,threshold,m)
            dd={d:cell(r['rows'][tag],threshold,m,coords,is_glm) for d,r in records.items() if r['rows'][tag]}
            if a.target=='official':
                for g0,raw in [(dd[d],records[d]['rows'][tag]) for d in dd]:
                    first=np.asarray(raw,float)[:,5]
                    g0['event']=first>0
                    g0['t']=np.where(g0['event'],first,PERIOD)
                    if key=='glm4':g0['design']=g0['design'][:,:4]
            if not a.frozen:
                g=pooled(dd)
                if is_glm:
                    start=np.zeros(g['design'].shape[1]);start[0]=np.log((g['weights']@g['event'])/(g['weights']@g['t']))
                else:start=m['drift']
                fit=optimize(g,start,is_glm)
                fit['donors']=list(dd)
                fit['events']=int(g['event'].sum())
                fit['windows']=len(g['t'])
                fit['event_design_rank']=int(np.linalg.matrix_rank(g['design'][g['event']]))
                arms[key]=fit
            else:
                th=dict(event_newton=np.array(params[tag][key]['theta']))
                if not is_glm:
                    th.update(old_voltage=np.array(m['drift']),
                              conditional_voltage=np.array(membrane[key]['newton']['theta']))
                arms[key]={n:{d:metrics(g,v,is_glm) for d,g in dd.items()} for n,v in th.items()}
        if a.frozen:
            summary={}
            for key,fit in arms.items():
                for n,don in fit.items():
                    summary[f'{key}/{n}']={q:float(np.mean([v[q] for v in don.values()]))
                                          for q in ['joint_nll','binary_nll','brier','mean_observed','mean_predicted']}
                    summary[f'{key}/{n}'].update({q:sum(v[q] for v in don.values())
                                                 for q in ['windows','events','official','both','predicted_events']})
            aa=arms['full']['event_newton'];base=arms['glm']['event_newton']
            draws=np.random.default_rng(813087).integers(0,len(aa),(4000,len(aa)))
            paired={}
            comparisons=[('glm',base),('drop_E',arms['drop_E']['event_newton']),('drop_P',arms['drop_P']['event_newton'])]
            if a.target=='official':comparisons.append(('glm4',arms['glm4']['event_newton']))
            for comp,other in comparisons:
                paired[comp]={}
                for q in ['joint_nll','binary_nll','brier']:
                    v=np.array([r[q]-other[d][q] for d,r in aa.items()])
                    paired[comp][q]=dict(mean=float(v.mean()),ci95=np.quantile(v[draws].mean(1),[.025,.975]).tolist())
            out[tag]=dict(by_arm=arms,macro=summary,full_minus=paired)
            print(tag,summary['full/event_newton'],summary['full/conditional_voltage'],summary['glm/event_newton'],paired['glm'])
        else:
            out[tag]=arms
            print(tag,[(k,r['windows'],r['events'],r['history'][-1],r['event_design_rank']) for k,r in arms.items()])
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
