"""Globally convex physical scale and drift using first passage OR killed surviving endpoint."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.integrate import cumulative_simpson,quad
from scipy.interpolate import CubicHermiteSpline
from full_price_force import module
from landmark_fit import law,object_,optimize,LOG2PI
from conditional_newton import diff

H=20.
ARMS=('full','drop_E','drop_P','uniform')


def chart(pde,price,m,cap):
    xx=np.arange(int(np.ceil(max(2.25,cap)*2048))+2,dtype=float)/2048
    e,ep,p,pp=pde.financial(price,np.r_[xx,1.])
    w=np.array(m['weights_constant_E_P'])
    v=w[0]+w[1]*e[:-1]/e[-1]+w[2]*p[:-1]/p[-1]
    dv=w[1]*ep[:-1]/e[-1]+w[2]*pp[:-1]/p[-1]
    if min(v)<=0:raise ValueError('nonpositive price shape')
    z=cumulative_simpson(v**-.5,x=xx,initial=0.)
    return CubicHermiteSpline(xx,z,v**-.5),CubicHermiteSpline(xx,v,dv)


def observation(rows,m,coord):
    x,i,s,t,ev,y,_=np.asarray(rows,float).T;event=ev.astype(bool)
    phi=np.c_[np.ones(len(x)),i,s,i*s]
    if m is None:
        v=np.full(len(x),1e-5);dx=x/np.sqrt(v);dy=y/np.sqrt(v)
    else:
        z,base=coord;k=np.exp(m['params'][0]+m['params'][1]*i+m['params'][2]*s)
        v=k*base(y);dx=z(x)/np.sqrt(k);dy=z(y)/np.sqrt(k)
    q=np.where(event,dx,dy-dx);sgn=np.where(event,1.,-1.)
    Q=np.column_stack([q,sgn[:,None]*t[:,None]*phi])
    const=np.where(event,.5*(LOG2PI+3*np.log(t))-np.log(dx),.5*(LOG2PI+np.log(t*v)))
    return dict(x=x,y=y,design=phi,design6=np.c_[phi,x-1,(x-1)**2],t=t,event=event,
                dx=dx,dy=dy,constant=const,Q=Q,c=2*dx*dy/t)


def pooled(data):
    gd={k:np.concatenate([r[k] for r in data.values()],axis=0) for k in next(iter(data.values()))}
    gd['weights']=np.concatenate([np.full(len(r['t']),1/len(data)/len(r['t'])) for r in data.values()])
    return gd


def pointwise(q,g):
    a=q[0];r=g['Q']@q;alive=~g['event'];u=g['c'][alive]*a*a
    n=g['constant']-np.log(a)+.5*r*r/g['t']
    n[alive]-=np.log(-np.expm1(-u))
    return n


def objective(q,g):
    a=q[0];w=g['weights'];Q=g['Q'];r=Q@q;alive=~g['event'];t=g['t']
    u=g['c'][alive]*a*a;eu=np.exp(-u);den=-np.expm1(-u)
    h=u*eu/den
    grad=(w*r/t)@Q
    grad[0]-=(1+2*w[alive]@h)/a
    Hess=Q.T@((w/t)[:,None]*Q)
    Hess[0,0]+=(1+2*w[alive]@(2*u*u*eu/(den*den)-h))/a**2
    return float(w@pointwise(q,g)),grad,Hess


def solve(g,start):
    q=np.asarray(start,float);hist=[]
    for it in range(100):
        val,grad,hes=objective(q,g)
        eig=float(np.linalg.eigvalsh(hes).min())
        hist.append([val,float(abs(grad).max()),eig])
        if abs(grad).max()<2e-9:break
        if eig<=0:raise ValueError('rank deficient joint Hessian')
        step=np.linalg.solve(hes,grad)
        for j in range(40):
            f=2.**-j;c=q-f*step
            if c[0]>0 and objective(c,g)[0]<=val-1e-4*f*(grad@step)+1e-14:break
        else:raise ValueError('line search')
        q=c
    if hist[-1][1]>1e-7:raise ValueError('nonconvergence')
    return q,hist


def fit(g):
    q,h=solve(g,[1.,0,0,0,0]);q2,h2=solve(g,[.11,-.3,.2,-.1,.12])
    d=np.array([.07*q[0],.4,.2,-.3,.7]);d/=np.linalg.norm(d)
    step=1e-5;v,gr,H=objective(q,g)
    vp,gp,_=objective(q+step*d,g);vm,gm,_=objective(q-step*d,g)
    err=abs(q-q2).max()
    assert err<5e-7
    return dict(param=q.tolist(),physical_variance_multiplier=float(1/q[0]**2),history=h,
                other_start_max_error=float(err),grad_error=float(abs((vp-vm)/(2*step)-gr@d)),
                hess_error=float(abs((gp-gm)/(2*step)-H@d).max()))


def score_phys(q,g):
    a=q[0];mu=g['design']@q[1:];ev=g['event'];t=g['t']
    full=pointwise(q,g)
    ls,lf,_,_=law(a*g['dx'],np.full(len(t),H),mu)
    tim=np.where(ev,full,-ls)
    binary=np.where(ev,-lf,-ls);alive_nll=full[~ev]+ls[~ev]
    assert abs(full.mean()-tim.mean()-len(alive_nll)/len(t)*alive_nll.mean())<1e-9
    return dict(unified=float(full.mean()),time=float(tim.mean()),binary=float(binary.mean()),
                alive_endpoint=float(alive_nll.mean()),predicted=float(np.exp(lf).sum()),
                hits=int(ev.sum()),windows=len(t))


def fit_base(g):
    hazard=optimize(dict(g,design=g['design6']),np.r_[-5.,np.zeros(g['design6'].shape[1]-1)],True)
    alive=~g['event'];P=g['design6'][alive];y=np.log(g['y'][alive]/g['x'][alive]);w=g['weights'][alive]
    w=w/w.sum();b=np.linalg.solve(P.T@(w[:,None]*P),P.T@(w*y))
    sd=np.sqrt(w@((y-P@b)**2));assert sd>0
    return dict(hazard=hazard['theta'],beta=b.tolist(),sd=float(sd),hazard_history=hazard['history'])


def score_base(base,g):
    P=g['design6'];lam=np.exp(P@np.array(base['hazard']));ev=g['event'];a=~ev;s=base['sd']
    time=lam*g['t']-ev*np.log(lam)
    binloss=np.where(ev,-np.log(-np.expm1(-H*lam)),H*lam)
    yy=g['y'][a]
    d=np.log(yy/g['x'][a])-P[a]@np.array(base['beta'])
    alive=.5*(LOG2PI+(d/s)**2)+np.log(s*yy)
    return dict(unified=float(time.mean()+alive.sum()/len(time)),time=float(time.mean()),binary=float(binloss.mean()),
                alive_endpoint=float(alive.mean()),predicted=float((-np.expm1(-H*lam)).sum()),hits=int(ev.sum()),windows=len(time))


def normalization():
    err=[]
    for z in [.01,.12,1.,5.,25.]:
        for mu in [-.7,0,.55]:
            for h in [1.,20.]:
                def density(v):
                    w=z+mu*h+v*np.sqrt(h)
                    return np.exp(-.5*v*v)/np.sqrt(2*np.pi)*(-np.expm1(-2*z*w/h))
                lim=max(-15.,(-z-mu*h)/np.sqrt(h))
                S=quad(density,lim,15,epsabs=1e-13)[0] if lim<15 else 0.
                _,lh,_,_=law(np.array([z]),np.array([h]),np.array([mu]))
                err.append(abs(S+np.exp(lh[0])-1))
    return float(max(err))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path)
    a=ap.parse_args();obs=json.loads(a.data.read_text());pms=json.loads(a.prices.read_text())['1']['arms']
    pde=module('financial_complete_price',a.pde_component);price=pde.reference(a.pricing)
    cap=max(max(max(r[0],r[5]) for r in s['rows']) for s in obs.values())
    old=json.loads(a.frozen.read_text())['fits'] if a.frozen else None
    models={};score={}
    for name in ARMS:
        pm=pms[name] if name in pms else None
        geometry=chart(pde,price,pm,cap) if pm else None
        dd={d:observation(v['rows'],pm,geometry) for d,v in obs.items()}
        g=pooled(dd)
        if name=='full':
            models['factorized']=old['factorized'] if old else fit_base(g)
            score['factorized']={d:score_base(models['factorized'],p) for d,p in dd.items()}
        models[name]=old[name] if old else fit(g)
        q=np.array(models[name]['param']);score[name]={d:score_phys(q,p) for d,p in dd.items()}
    macro={arm:{k:float(np.mean([s[k] for s in tab.values()])) for k in ('unified','binary','time','alive_endpoint')} for arm,tab in score.items()}
    delta={}
    for arm,tab in score.items():
        delta[arm]={k:diff([r[k] for r in score['full'].values()],[tab[d][k] for d in score['full']]) for k in macro[arm]}
        macro[arm].update({k:sum(v[k] for v in tab.values()) for k in ('predicted','windows','hits')})
    err=normalization();assert err<2e-10
    out=dict(fits=models,peeked_at_held=bool(old),by_donor=score,summary=macro,paired_full_minus=delta,
             independent_mass_normalization=err,observed_prefix_hits=np.sum([d['prefix_hits'] for d in obs.values()],axis=0).tolist())
    a.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
