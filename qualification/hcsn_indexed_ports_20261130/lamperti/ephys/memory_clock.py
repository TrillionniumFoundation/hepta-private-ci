"""Affine positive distance in a causal voltage-memory state, exact censored-event training."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit,log_ndtr
from coarsened_fit import ARMS,H,chart,observation
from conditional_newton import diff
from full_price_force import module
from landmark_fit import LOG2PI,law
from voltage_history import hist_obs

RIDGE=1e-4
LOW,HIGH=1e-4,100.


def inputs(g,mem):
    s=expit(g['design'][:,-2:]);a,b=s.T
    basis=np.c_[(1-a)*(1-b),a*(1-b),(1-a)*b,a*b] if mem else np.ones((len(s),1))
    return dict(B=basis,X=g['design'],dx=g['dx'],t=g['t'],ev=g['event'])


def combined(dd):
    r={k:np.concatenate([v[k] for v in dd.values()]) for k in next(iter(dd.values()))}
    r['w']=np.concatenate([np.full(len(p['t']),1/len(dd)/len(p['t'])) for p in dd.values()]);return r


def objective(par,g,center,ridge):
    B,X=g['B'],g['X'];n=B.shape[1];alpha=par[:n];theta=par[n:]
    a=B@alpha;d=a*g['dx'];t=g['t'];mu=X@theta;w=g['w'];ev=g['ev'];sd=np.sqrt(t)
    ls,_,gmu,_=law(d,t,mu)
    b=(-d+mu*t)/sd;U=np.exp(-2*mu*d+log_ndtr(b)-ls)
    M=np.exp(-.5*b*b-.5*LOG2PI-log_ndtr(b))
    gd=-2*U*(M/sd+mu)
    q=d+mu*t
    den=.5*(LOG2PI+3*np.log(t))-np.log(d)+.5*q*q/t
    loss=w@np.where(ev,den,-ls)
    ga=(w*g['dx']*np.where(ev,-1/d+q/t,gd))@B
    gb=(w*np.where(ev,q,gmu))@X
    factor=4/n
    loss+=.5*ridge*(factor*np.sum((alpha-center)**2)+theta[1:]@theta[1:])
    return float(loss),np.r_[ga+ridge*factor*(alpha-center),gb+ridge*np.r_[0.,theta[1:]]]


def solve(g,center,start,ridge):
    n=g['B'].shape[1]
    opt=minimize(lambda p:objective(p,g,center,ridge),start,method='L-BFGS-B',jac=True,
                 bounds=[(LOW,HIGH)]*n+[(None,None)]*g['X'].shape[1],
                 options=dict(maxiter=2000,maxls=60,ftol=2.22e-15,gtol=1e-10,maxcor=20))
    p=opt.x;loss,grad=objective(p,g,center,ridge)
    proj=grad.copy()
    for j in range(n):
        if p[j]<=LOW+1e-8:proj[j]=min(0.,proj[j])
        if p[j]>=HIGH-1e-8:proj[j]=max(0.,proj[j])
    return dict(param=p.tolist(),loss=loss,projected_gradient=float(abs(proj).max()),iterations=int(opt.nit),status=str(opt.message))


def fit(dd,g,center,mem):
    n=g['B'].shape[1]
    s0=np.r_[np.repeat(center,n),np.zeros(g['X'].shape[1])]
    s1=np.r_[np.linspace(.7,1.5,n)*center,np.linspace(.2,-.2,g['X'].shape[1])]
    r0=solve(g,center,s0,RIDGE);r1=solve(g,center,s1,RIDGE)
    p=np.array(r0['param']);o,gr=objective(p,g,center,RIDGE)
    direction=np.linspace(.1,.7,len(p));direction[:n]*=np.maximum(p[:n],LOW);direction/=np.linalg.norm(direction)
    h=1e-6
    vp=objective(p+h*direction,g,center,RIDGE)[0];vm=objective(p-h*direction,g,center,RIDGE)[0]
    assert max(r0['projected_gradient'],r1['projected_gradient'])<1e-5
    assert abs(r0['loss']-r1['loss'])<1e-8
    return dict(result=r0,other_start=r1,raw_parameter_difference=float(abs(p-np.array(r1['param'])).max()),
                objective_discrepancy=abs(r0['loss']-r1['loss']),gradient_direction_error=abs((vp-vm)/2/h-gr@direction),
                center=center)


def eval_physical(par,g):
    B=g['B'];n=B.shape[1];mu=g['X']@par[n:]
    d=(B@par[:n])*g['dx'];t=g['t'];ev=g['ev'];ls,lf,_,_=law(d,np.full(len(t),H),mu)
    de=.5*(LOG2PI+3*np.log(t))-np.log(d)+.5*(d+mu*t)**2/t
    return dict(time=float(np.where(ev,de,-ls).mean()),binary=float(np.where(ev,-lf,-ls).mean()),predicted=float(np.exp(lf).sum()),
                windows=len(ev),hits=int(ev.sum()),min_a=float((B@par[:n]).min()),max_a=float((B@par[:n]).max()))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','history-reference','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args();read=lambda p:json.loads(p.read_text())
    obs=read(a.data);prices=read(a.prices)['1']['arms'];hfit=read(a.history_reference)['fits'];old=read(a.frozen)['fits'] if a.frozen else None
    pde=module('causal_history_clock_price',a.pde_component);pr=pde.reference(a.pricing)
    cap=max(max(max(row[0],row[5]) for row in s['rows']) for s in obs.values())
    fits={};score={}
    for arm in ARMS:
        m=prices.get(arm);shape=chart(pde,pr,m,cap) if m else None
        raw={d:hist_obs(v['rows'],m,shape,True) for d,v in obs.items()}
        for mode in ['constant','moving']:
            tag=arm+'_'+mode;is_mem=mode=='moving'
            ww={d:inputs(v,is_mem) for d,v in raw.items()};g=combined(ww)
            if old:fits[tag]=old[tag]
            else:
                if not is_mem:
                    # Original four covariates calibrate the regularization center on the training donors only.
                    seed=dict(g,X=g['X'][:,:4]);pre=solve(seed,.12,np.r_[.12,np.zeros(4)],0.)
                    center=pre['param'][0]
                fits[tag]=fit(ww,g,center,is_mem)
            par=np.asarray(fits[tag]['result']['param']);score[tag]={d:eval_physical(par,v) for d,v in ww.items()}
        if arm=='full':
            theta=np.array(hfit['factorized']['hazard']);score['hazard']={}
            for d,r in raw.items():
                lam=np.exp(r['design6']@theta);ev=r['event'];ls=-H*lam;lf=np.log(-np.expm1(ls))
                score['hazard'][d]=dict(time=float(np.mean(lam*r['t']-ev*np.log(lam))),
                         binary=float(np.where(ev,-lf,-ls).mean()),predicted=float((-np.expm1(ls)).sum()),
                         hits=int(ev.sum()),windows=len(ev))
    summaries={};gap={};full=score['full_moving']
    for name,by in score.items():
        summaries[name]={k:float(np.mean([s[k] for s in by.values()])) for k in ('time','binary')}
        summaries[name].update({k:sum(s[k] for s in by.values()) for k in ('hits','windows','predicted')})
        gap[name]={k:diff([s[k] for s in full.values()],[by[d][k] for d in full]) for k in ('time','binary')}
    a.output.write_text(json.dumps(dict(fits=fits,by_donor=score,summary=summaries,full_minus=gap),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
