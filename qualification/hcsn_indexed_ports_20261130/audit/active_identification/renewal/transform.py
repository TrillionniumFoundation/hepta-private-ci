"""Recover an interval law allowing independent input-specific missed spikes."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.special import expit

from thinning import hidden_group

P=np.array([.35,.85])
S=np.array([.08,.25,.8,2.4])


def parts(speed,recovery,mix,p):
    c=speed**2*p**2*(1-mix*p)
    d=speed*mix*p*p
    t=speed*(1+(1-mix)*p)
    return c,d,t


def analytic_log_odds(speed,recovery,mix,p,s=S):
    c,d,t=parts(speed,recovery,mix,p)
    return np.log(recovery)+np.log(c+d*s)-np.log(s)-np.log(s*s+(recovery+t)*s+c+recovery*(t-d))


def explicit(values,p=P):
    z=[];t2=[];c0=[];condition=[]
    for y in values:
        X=np.stack([y*S*S,y*S,y-1.,-S],axis=1)
        coeff=np.linalg.solve(X,-y*S**3)
        c2,c1,b0,b1=coeff
        z.append(b0/b1);t2.append(c2);c0.append(b0);condition.append(np.linalg.cond(X))
    speed=(z[0]-z[1])/(p[1]-p[0])
    mix=speed/(z[0]+speed*p[0])
    r=np.mean(np.array(t2)-speed*(1+(1-mix)*p))
    q=c0/(r*speed**2*p*p*(1-mix*p))
    return np.r_[speed,r,mix,q],condition


def bounded(values,whitening):
    logr=np.log(values/(1-values))
    def profile(theta,ret=False):
        speed,r=np.exp(theta[:2]);mix=theta[2]
        resid=[];qs=[]
        for i,p in enumerate(P):
            raw=logr[i]-analytic_log_odds(speed,r,mix,p)
            w=whitening[i]
            scale=w@np.ones(4)
            y=w@raw
            shift=np.clip(np.dot(scale,y)/np.dot(scale,scale),np.log(.05),0.)
            qs.append(np.exp(shift))
            resid.extend(y-scale*shift)
        if ret:return np.r_[speed,r,mix,qs]
        return np.array(resid)
    lower=[np.log(.05),np.log(.05),0.];upper=[np.log(25.),np.log(25.),1.]
    fits=[]
    for a,b,k in ((1.,1.,.25),(3.,1.,.75)):
        theta=np.r_[np.log([a,b]),k]
        res=least_squares(profile,theta,bounds=(lower,upper),max_nfev=90,ftol=2e-7,xtol=2e-7,gtol=2e-7)
        fits.append((res.cost,res.x))
    return profile(min(fits,key=lambda x:x[0])[1],True)


def suite():
    err=[];cases=0
    for p in (P,np.array([.25,.75])):
        for speed,r in ((.6,2.1),(3.,2.),(6.,.7)):
            for k in (.18,.25,.53,.82,.95):
                for q in ((.85,.75),(.7,1.),(1.,1.)):
                    y=np.stack([expit(analytic_log_odds(speed,r,k,v)+np.log(qi)) for v,qi in zip(p,q)])
                    est,cond=explicit(y,p)
                    err.append([np.max(np.abs(est-np.r_[speed,r,k,q])),max(cond)])
                    cases+=1
    u=np.max(err,axis=0);assert u[0]<2e-5
    degenerate=[]
    for speed,r,k,p in ((3.,3*(1/.5-.85),.5,.85),(3.,2.,1/(1+.85),.85)):
        y=expit(analytic_log_odds(speed,r,k,p)+np.log(.8))
        X=np.stack([y*S*S,y*S,y-1.,-S],axis=1)
        degenerate.append(dict(physical=[speed,r,k],drive=p,rank=int(np.linalg.matrix_rank(X)),singular_values=np.linalg.svd(X,compute_uv=False).tolist()))
    assert all(x['rank']==3 for x in degenerate)
    return dict(identifiable_cases=cases,max_all_parameter_error=u[0],max_condition=u[1],degenerate=degenerate)


def evaluate_case(mix):
    rng=np.random.default_rng([2026113055,int(100*mix)]);q=np.array([.85,.75]);sizes=(250,2500,25000)
    rows={n:[] for n in sizes}
    for i in range(256):
        gaps=[hidden_group(rng,p,3.,2.,mix,det,1,max(sizes))[0] for p,det in zip(P,q)]
        transforms=[np.exp(-x[:,None]*S) for x in gaps]
        for n in sizes:
            vals=np.stack([t[:n].mean(0) for t in transforms])
            white=[]
            for t,v in zip(transforms,vals):
                cov=np.cov(t[:n],rowvar=False,ddof=0)
                jac=1/(v*(1-v)); logcov=cov*jac[None,:]*jac[:,None]
                logcov+=np.eye(4)*1e-6*np.trace(logcov)/4.
                white.append(np.linalg.inv(np.linalg.cholesky(logcov)))
            try:direct,cond=explicit(vals)
            except (np.linalg.LinAlgError,FloatingPointError):direct=np.repeat(np.nan,5)
            inverse=bounded(vals,white)
            rows[n].append(np.r_[direct,inverse])
    result=[]
    for n,entries in rows.items():
        a=np.array(entries);one={}
        for index,name in ((0,"explicit"),(5,"constrained")):
            v=a[:,index:index+5];finite=np.all(np.isfinite(v),axis=1)
            legal=finite&(v[:,0]>0)&(v[:,1]>0)&(v[:,2]>=0)&(v[:,2]<=1)&(v[:,3]>0)&(v[:,3]<=1)&(v[:,4]>0)&(v[:,4]<=1)
            one[name]=dict(finite_fraction=float(finite.mean()),all_physical_fraction=float(legal.mean()),mix_quantiles=np.quantile(v[finite,2],[.025,.5,.975]).tolist(),
                           detection_medians=np.median(v[finite,3:5],axis=0).tolist(),mix_rmse=float(np.sqrt(np.mean((v[finite,2]-mix)**2))),
                           mix_endpoint_fraction=float((finite&((v[:,2]<1e-5)|(v[:,2]>1-1e-5))).mean()))
        result.append(dict(intervals_per_drive=n,**one))
    return dict(true_mix=mix,results=result)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);p.add_argument("--mix",type=float)
    o=p.parse_args();data=evaluate_case(o.mix) if o.mix is not None else suite()
    with o.output.open("x") as f:
        json.dump(data,f,sort_keys=True,indent=2,allow_nan=False);f.write("\n")
