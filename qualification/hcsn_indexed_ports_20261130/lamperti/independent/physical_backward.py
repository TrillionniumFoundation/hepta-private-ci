"""Solve delayed count-tail backward equations directly in physical margin x, including tangents."""
import argparse
from functools import lru_cache
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg.lapack import dgttrf,dgttrs

START=.35
RESET=.20
REST=.08
T=1.
BASE_VOL=.22
KE=.025
KP=.018
MU=-.25


def reference(path):
    spec=importlib.util.spec_from_file_location('physical_contract_reference',path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod.Prices(mod.Contract())


def financial(pricer,x):
    y=np.log1p(x)
    equity=[]
    slope=[]
    for u in y:
        a=np.exp(-pricer.gamma*u)*pricer.cash_integral(-pricer.gamma,0.,u)
        c=np.exp(pricer.eta*u)*pricer.cash_integral(pricer.eta,u,np.inf)
        scale=pricer.speed*pricer.boundary
        equity.append((a+c)/scale)
        slope.append((-pricer.gamma*a+pricer.eta*c)/(scale*np.exp(u)))
    p=np.exp(-pricer.gamma*y)/pricer.gamma
    pp=-np.exp(-(pricer.gamma+1)*y)
    return np.array(equity),np.array(slope),p,pp


def direct_grid(pricer,upper,dx):
    n=round(upper/dx)
    x=np.arange(1,n)*dx
    assert abs(n*dx-upper)<1e-10
    for knot in [START,RESET]:
        assert abs(knot/dx-round(knot/dx))<1e-10
    return financial(pricer,x)


def rates(prices,kp,dx):
    e,ep,p,pp=prices
    v=BASE_VOL**2+4*KE*e+4*kp*p
    b=MU*np.sqrt(v)+KE*ep+kp*pp
    dv=4*p
    db=.5*MU*dv/np.sqrt(v)+pp
    def tri(variance,drift):
        diffusion=.5*variance/dx**2
        advection=.5*drift/dx
        return (diffusion-advection,-2*diffusion,diffusion+advection)
    gen=tri(v,b)
    assert min(np.min(gen[0]),np.min(gen[2]))>0
    return gen,tri(dv,db)


def apply(tri,val,bound):
    left,center,right=tri
    result=center[:,None]*val
    result[1:]+=left[1:,None]*val[:-1]
    result[:-1]+=right[:-1,None]*val[1:]
    result[0]+=left[0]*bound
    return result


def solve(prices,dx,steps,kp=KP,tangent=True):
    gen,dgen=rates(prices,kp,dx)
    dt=T/steps
    lag=round(REST/dt)
    assert abs(lag*dt-REST)<1e-12
    n=len(gen[0])
    ix0=round(START/dx)-1
    idr=round(RESET/dx)-1
    u=np.zeros((n,3))
    w=np.zeros_like(u)
    hist=np.zeros((steps+1,3))
    grad_hist=np.zeros_like(hist)
    diag_mass=0.
    @lru_cache(maxsize=3)
    def factor(half):
        lo,cent,hi=gen
        f=dgttrf(-half*lo[1:],1-half*cent,-half*hi[:-1])
        assert f[-1]==0
        return f[:-1]
    def backsub(f,rhs):
        ans,info=dgttrs(*f,np.asfortranarray(rhs),overwrite_b=1)
        assert info==0
        return ans
    def boundary(frame):
        t=frame-lag
        zeros=np.zeros(2)
        # Fractional frame is used only inside the very first Rannacher half step,
        # before the first refractory interval can finish.
        if t<0:
            return np.r_[1.,zeros],np.r_[0.,zeros]
        assert abs(t-round(t))<1e-9
        return np.r_[1.,hist[round(t),:2]],np.r_[0.,grad_hist[round(t),:2]]
    def advance(u,w,fb,fe,theta):
        old,old_w=boundary(fb)
        new,new_w=boundary(fe)
        blend=(1-theta)*old+theta*new
        blend_w=(1-theta)*old_w+theta*new_w
        inc=(fe-fb)*dt
        f=factor(inc*theta)
        rhs=u+inc*(1-theta)*apply(gen,u,np.zeros(3))
        rhs[0]+=inc*gen[0][0]*blend
        updated=backsub(f,rhs)
        if tangent:
            forcing=apply(dgen,(1-theta)*u+theta*updated,blend)
            wrhs=w+inc*((1-theta)*apply(gen,w,np.zeros(3))+forcing)
            wrhs[0]+=inc*gen[0][0]*blend_w
            w=backsub(f,wrhs)
        return updated,w
    for i in range(1,steps+1):
        if i==1:
            u,w=advance(u,w,0.,.5,1.)
            u,w=advance(u,w,.5,1.,1.)
        else:
            u,w=advance(u,w,i-1,i,.5)
        hist[i]=u[idr]
        grad_hist[i]=w[idr]
        diag_mass=max(diag_mass,float(max(0.,-u.min(),u.max()-1)))
    result=dict(prob=u[ix0].tolist(),d_kappa_p=w[ix0].tolist(),
                upper=(n+1)*dx,dx=dx,steps=steps,max_principle_violation=diag_mass)
    assert np.all(np.diff(u[ix0])<=0) and diag_mass<1e-10
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pricing',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    price=reference(args.pricing)
    mesh=lru_cache(None)(lambda upper,dx:direct_grid(price,upper,dx))
    # Rates and boundary are recomputed on every changed spatial domain.
    runs={}
    def record(tag,upper,dx,steps):
        runs[tag]=solve(mesh(upper,dx),dx,steps)
        print(tag,runs[tag]['prob'],runs[tag]['d_kappa_p'],flush=True)
    for n in [200,400,800,1600]:
        record('time_'+str(n),3.,.00625,n)
    for dx in [.025,.0125,.00625,.003125,.0015625]:
        record('space_'+str(dx),3.,dx,1600)
    for upper in [1.,1.5,2.,3.,4.]:
        record('upper_'+str(upper),upper,.00625,800)
    # One finer diagonal solve estimates temporal error remaining at the final dx.
    record('finest',3.,.0015625,3200)
    # Also verify that an even farther wall leaves the most refined answer stable.
    record('finest_far',4.,.0015625,3200)
    record('refined_space',3.,.00078125,3200)
    record('refined',3.,.00078125,6400)
    exact=runs['finest']['d_kappa_p']
    fd={}
    for h in [1e-4,2e-5,5e-6]:
        hi=solve(mesh(3.,.0015625),.0015625,3200,KP+h,False)['prob']
        lo=solve(mesh(3.,.0015625),.0015625,3200,KP-h,False)['prob']
        numerical=(np.array(hi)-lo)/(2*h)
        fd[str(h)]=dict(numerical=numerical.tolist(),difference=(numerical-exact).tolist())
    x=np.array([.02,.2,.35,1.,2.])
    eq,ep,_,_=financial(price,x)
    num=np.array([(price.equity(np.log1p(t+1e-5))-price.equity(np.log1p(t-1e-5)))/
                  (2e-5*price.boundary) for t in x])
    assert np.max(abs(ep-num))<1e-7
    out=dict(parameters=dict(initial=START,reset=RESET,refractory=REST,T=T,a0=BASE_VOL,
                            kappa_e=KE,kappa_p=KP,mu=MU,contract=vars(price.p)),
             price=dict(boundary=price.boundary,gamma=price.gamma,
                        equity_slope_difference=(ep-num).tolist()),
             runs=runs,independent_fd=fd)
    for label,high,coarse,med in [('previous','finest','space_0.003125','space_0.0015625'),
                                  ('refined','refined','finest','refined_space')]:
        # Coarse and high halve both dx and dt. A directional O(h^2,dt^2)
        # Richardson extrapolation forms a mesh independent numerical estimate.
        out.setdefault('richardson',{})[label]={k:(np.array(runs[high][k])+
              (np.array(runs[high][k])-runs[coarse][k])/3).tolist() for k in ['prob','d_kappa_p']}
        out['richardson'][label]['separate_time_difference']={k:(np.array(runs[high][k])-
              runs[med][k]).tolist() for k in ['prob','d_kappa_p']}
    args.output.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    main()
