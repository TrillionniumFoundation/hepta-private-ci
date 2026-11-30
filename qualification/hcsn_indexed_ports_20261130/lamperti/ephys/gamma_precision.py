"""A positive Gamma continuum of physical initial distances and drifts; closed-form killed densities."""
import argparse
import json
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq,minimize
from scipy.special import digamma,gammaln,logsumexp,roots_jacobi
from coarsened_fit import H,chart,pooled
from conditional_newton import diff
from full_price_force import module
from true_debt import family
from voltage_history import hist_obs
from two_mode import weighted_fit

STATE={};RIDGE=1e-4;LOG2PI=float(np.log(2*np.pi));KLO=.15;KHI=128.


def posterior(g,theta,s,k):
    X=g['design6'];Q=g['Q'];t=g['t'];alive=~g['event'];p=k+.5
    z=Q[:,0]+Q[:,1:]@theta;beta=k*np.exp(-(X@s));R=beta+.5*z*z/t
    logR=np.log(R)
    Ew=p/R;Elog=digamma(p)-logR
    nll=g['constant']+gammaln(k)-gammaln(p)-k*np.log(beta)+p*logR
    off=np.log1p(g['c'][alive]/R[alive]);log_r=-p*off
    gap=-np.expm1(log_r);fac=np.exp(log_r)/gap
    nll[alive]-=np.log(gap)
    Ew[alive]*=1+fac*(-np.expm1(-off));Elog[alive]+=fac*off
    return nll,Ew,Elog,beta,z


def value_grad(par,g):
    d=g['design'].shape[1];theta=par[:d];s=par[d:-1];k=par[-1];w=g['weights']
    loss,Ew,Elog,beta,z=posterior(g,theta,s,k)
    gt=(w*Ew*z/g['t'])@g['Q'][:,1:]+RIDGE*np.r_[0.,theta[1:]]
    gs=(w*(k-beta*Ew))@g['design6']+RIDGE*np.r_[0.,s[1:]]
    gk=w@(digamma(k)-np.log(beta)-1-Elog+beta*Ew/k)
    obj=w@loss+.5*RIDGE*(theta[1:]@theta[1:]+s[1:]@s[1:])
    return float(obj),np.r_[gt,gs,gk]


def mstep(g,theta,s,k,Ew,Elog):
    Q=g['Q'];V=Q[:,1:];X=g['design6'];w=g['weights'];tn=w*Ew/g['t']
    tr=np.diag(np.r_[0.,np.full(len(theta)-1,RIDGE)])
    theta=-np.linalg.solve(V.T@(tn[:,None]*V)+tr,(tn*Q[:,0])@V)
    reg=np.r_[0.,np.full(len(s)-1,RIDGE)]
    def scoef(b):
        Y=X@b;z=Ew*np.exp(-Y)
        val=k*(w@(Y+z))+.5*(reg*b)@b
        return val,(k*w*(1-z))@X+reg*b,X.T@((k*w*z)[:,None]*X)+np.diag(reg)
    for _ in range(30):
        v,grad,he=scoef(s)
        if max(abs(grad))<1e-10:break
        step=np.linalg.solve(he,grad)
        for i in range(40):
            a=2.**-i;new=s-a*step
            if scoef(new)[0]<=v-1e-4*a*(grad@step)+1e-13:break
        else:raise ValueError('gamma scale M-step line search')
        s=new
    logs=X@s
    C=w@(logs-Elog+Ew*np.exp(-logs))-1.
    def f(q):return digamma(q)-np.log(q)+C
    if f(KLO)>=0:k=KLO
    elif f(KHI)<=0:k=KHI
    else:k=brentq(f,KLO,KHI)
    return theta,s,k


def fit_one(item):
    name,g,q=STATE[item];w=g['weights'];pdim=g['design6'].shape[1];runs=[]
    for initial in [.75,3.,12.]:
        theta=q[1:]/q[0];s=np.r_[2*np.log(q[0]),np.zeros(pdim-1)];k=initial
        hist=[];last=np.inf;stable=0
        for i in range(101):
            loss,Ew,Elog,_,_=posterior(g,theta,s,k)
            val=w@loss+.5*RIDGE*(theta[1:]@theta[1:]+s[1:]@s[1:])
            if val>last+2e-9:raise ValueError(('ECM increase',name,i,val,last))
            if i in (0,50,100):hist.append([i,float(val)])
            stable=stable+1 if last-val<1e-8 else 0
            if stable>=3 or i==100:break
            last=val;theta,s,k=mstep(g,theta,s,k,Ew,Elog)
        init=np.r_[theta,s,k]
        lb=minimize(value_grad,init,args=(g,),jac=True,method='L-BFGS-B',
                    bounds=[(None,None)]*(len(init)-1)+[(KLO,KHI)],
                    options=dict(ftol=2.22e-15,gtol=2e-9,maxiter=2000,maxls=70,maxcor=25))
        par=lb.x;end,gg=value_grad(par,g);kkt=gg.copy()
        if par[-1]<=KLO+1e-9:kkt[-1]=min(gg[-1],0.)
        if par[-1]>=KHI-1e-9:kkt[-1]=max(gg[-1],0.)
        assert end<=val+2e-9
        dvec=np.linspace(.07,.69,len(par));dvec/=np.linalg.norm(dvec)
        h=2e-6
        d_err=abs((value_grad(par+h*dvec,g)[0]-value_grad(par-h*dvec,g)[0])/(2*h)-gg@dvec)
        runs.append(dict(param=par.tolist(),k=float(par[-1]),penalized_nll=end,ecm_history=hist,ecm_iterations=i,
                         polish_iterations=int(lb.nit),kkt=float(abs(kkt).max()),directional_error=float(d_err)))
    ix=int(np.argmin([z['penalized_nll'] for z in runs]))
    return item,dict(best=ix,starts=runs)


def cdf_log(d,m,be,k,t,n):
    # Integrate the positive closed density with u^(k-1) factored into a Jacobi weight.
    d=np.asarray(d);m=np.asarray(m);be=np.asarray(be);p=k+.5
    nodes,weight=roots_jacobi(n,0.,k-1.)
    u=(1+nodes)/2
    R=be[:,None]*t*u[None,:]+.5*(d[:,None]+m[:,None]*t*u[None,:])**2
    pre=np.log(d)+k*np.log(be)+gammaln(p)-gammaln(k)-.5*LOG2PI+k*np.log(t)
    val=pre+logsumexp(np.log(weight)[None,:]-k*np.log(2)-p*np.log(R),axis=1)
    return val


def tails(d,m,be,k,t):
    a=cdf_log(d,m,be,k,t,48);b=cdf_log(d,m,be,k,t,96)
    c=b.copy()
    ix=(abs(a-b)>2e-8)|(b>np.log(.97))
    for j in np.flatnonzero(ix):
        # An independent positive adaptive integral for unusually narrow peaks.
        y=d[j];mu=m[j];beta=be[j];p=k+.5
        pre=np.log(y)+k*np.log(beta)+gammaln(p)-gammaln(k)-.5*LOG2PI+k*np.log(t)
        def kernel(u):
            return np.exp(pre-p*np.log(beta*t*u+.5*(y+mu*t*u)**2))
        F=quad(kernel,0,1,weight='alg',wvar=(k-1.,0),epsabs=2e-13,epsrel=2e-11,limit=180)[0]
        if not 0<F<1:raise ValueError(('adaptive FPT probability not interior',F,k,y,mu,beta))
        c[j]=np.log(F)
    if not np.all(c<0):raise ValueError('hit probability >=1')
    ls=np.log(-np.expm1(c))
    return ls,c,float(np.max(abs(a-b))),int(ix.sum())


def score(g,par):
    d=g['design'].shape[1];theta=par[:d];s=par[d:-1];k=par[-1];J,_,_,be,_=posterior(g,theta,s,k)
    mu=g['design']@theta;ls,lf,err,ref=tails(g['dx'],mu,be,k,H)
    ev=g['event'];time=np.where(ev,J,-ls);sur=J[~ev]+ls[~ev]
    early=ev&(g['t']<=5);late=ev&~early
    assert abs(J.mean()-time.mean()-sur.sum()/len(J))<1e-8
    return dict(unified=float(J.mean()),time=float(time.mean()),binary=float(np.where(ev,-lf,-ls).mean()),
                alive_endpoint=float(sur.mean()),predicted=float(np.exp(lf).sum()),hits=int(ev.sum()),windows=len(J),
                early=int(early.sum()),early_time_contribution=float(time[early].sum()/len(J)),
                late_time_contribution=float(time[late].sum()/len(J)),censor_contribution=float(time[~ev].sum()/len(J)),
                quadrature_logF_max_change=err,adaptive_rows=ref)


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','bond','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);ap.add_argument('--hazard',type=Path);ap.add_argument('--double-bond',type=Path)
    a=ap.parse_args();read=lambda p:json.loads(p.read_text());prices=read(a.prices)['1']['arms'];bond=read(a.bond)['arms']
    data=read(a.data);pp=module('gamma_full_price',a.pde_component);pr=pp.reference(a.pricing);deb=family(pp)
    cap=max(max(max(r[0],r[5]) for r in z['rows']) for z in data.values())
    dd={}
    for key,mod,m in [('bond',deb,bond['full']),('power',pp,prices['full']),('no_credit',deb,bond['remove_L']),('uniform',None,None)]:
        geom=chart(mod,pr,m,cap) if mod else None
        dd[key]={d:hist_obs(z['rows'],m,geom,True) for d,z in data.items()}
        if not a.frozen:
            g=pooled(dd[key]);q,_=weighted_fit(g,g['weights'],(0.,np.inf));STATE[key]=(key,g,q)
    if a.frozen:fits=read(a.frozen)['fits']
    else:
        with ProcessPoolExecutor(4,mp_context=mp.get_context('fork')) as pool:fits=dict(pool.map(fit_one,dd))
    sc={k:{d:score(g,np.array(fits[k]['starts'][fits[k]['best']]['param'])) for d,g in row.items()} for k,row in dd.items()}
    if a.hazard:
        hz=read(a.hazard)['by_donor'];sc.update({k:hz[k] for k in ['ph22','weibull','physical']})
    if a.double_bond:sc['double_bond']=read(a.double_bond)['by_donor']['full']
    macro={};gaps={};full=sc['bond']
    for n,rr in sc.items():
        macro[n]={k:float(np.mean([z[k] for z in rr.values()])) for k in ['unified','time','binary','alive_endpoint']}
        macro[n].update({k:sum(z[k] for z in rr.values()) for k in ['predicted','hits','windows']})
        gaps[n]={k:diff([v[k] for v in full.values()],[rr[d][k] for d in full]) for k in ['unified','time','binary','alive_endpoint']}
    a.output.write_text(json.dumps(dict(fits=fits,by_donor=sc,summary=macro,bond_minus=gaps),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
