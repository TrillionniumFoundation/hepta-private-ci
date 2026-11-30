"""Frozen physical 80-ms repeated-spike count forecasts versus same-input Poisson/negative binomial."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import gammaln,log_ndtr,logsumexp
from scipy.stats import nbinom,poisson
from coarsened_fit import chart
from conditional_newton import diff
from gamma_closed_port import logtails
from strong_hazard import newton
from two_mode import logmix
from true_debt import family
from full_price_force import module

PERIOD=80.;REF=2.;NMAX=40;SHAPES=(.25,.5,1.,2.,4.,8.,16.,64.,float('inf'))


def arrays(v):
    rr=v['rows'];x,i,s,u,h=np.array([r[:5] for r in rr]).T
    P=np.c_[np.ones(len(x)),i,s,i*s,x-1,(x-1)**2,u,h];V=np.c_[P[:,:4],u,h]
    return dict(x=x,i=i,s=s,P=P,V=V,c=np.array([len(r[5]) for r in rr]),official=np.array([len(r[6]) for r in rr]))


def combine(dd):
    g={key:np.concatenate([r[key] for r in dd.values()]) for key in next(iter(dd.values()))}
    g['w']=np.concatenate([np.full(len(r['x']),1/len(dd)/len(r['x'])) for r in dd.values()])
    return g


def geom_data(g,shape,arm,model,kind):
    z,_=shape;P=g['P'];X=g['V']
    root=np.sqrt(np.exp(arm['params'][0]+arm['params'][1]*g['i']+arm['params'][2]*g['s']))
    base=dict(d=z(g['x'])/root,root=root,z=z,kind=kind,n=len(P))
    if kind=='gamma':
        q=np.array(model['param']);k=q[-1]
        return dict(base,m=X@q[:6],beta=k*np.exp(-(P@q[6:-1])),k=k)
    q=np.asarray(model['q']);return dict(base,drift=X@q[:,1:].T,scales=q[:,0],gate=P@np.array(model['gate']))


def point(d,m,t):
    u=np.sqrt(t);A=(d+m*t)/u;B=(-d+m*t)/u
    I=-2*m*d+log_ndtr(B);G=log_ndtr(A)
    return G+np.log(-np.expm1(np.minimum(-1e-16,I-G))),np.minimum(0.,np.logaddexp(log_ndtr(-A),I))


def tails(g,n,xreset):
    """n may differ across windows. Operate only on the physical support."""
    n=np.broadcast_to(n,(g['n'],));L0=np.zeros(len(n));L1=np.full(len(n),-np.inf)
    zero=n<=0;L0[zero]=-np.inf;L1[zero]=0.
    time=PERIOD-(n-1)*REF;use=(n>=1)&(time>0)
    if not use.any():return L0,L1
    d=g['d'][use]+(n[use]-1)*g['z'](xreset)/g['root'][use];t=time[use]
    if g['kind']=='gamma':
        S,F=logtails(d,g['m'][use],g['beta'][use],g['k'],t)
    else:
        vals=[point(s*d,g['drift'][use,j],t) for j,s in enumerate(g['scales'])]
        S,F=[logmix(a,b,g['gate'][use])[0] for a,b in zip(*vals)]
    L0[use]=S;L1[use]=F;return L0,L1


def logprob(g,n,xreset):
    # Adjacent tails can be nearly identical for a mixture whose components
    # saturate in opposite directions. Subtract inside each mode first.
    if g['kind']=='double':
        components=[]
        for j,scale in enumerate(g['scales']):
            def mode(k):
                k=np.broadcast_to(k,(g['n'],));time=PERIOD-(k-1)*REF
                L0=np.zeros(g['n']);L1=np.full(g['n'],-np.inf)
                L0[k<=0]=-np.inf;L1[k<=0]=0.
                use=(k>=1)&(time>0)
                if use.any():
                    d=g['d'][use]+(k[use]-1)*g['z'](xreset)/g['root'][use]
                    L0[use],L1[use]=point(scale*d,g['drift'][use,j],time[use])
                return L0,L1
            components.append(difference(*mode(n),*mode(n+1)))
        return logmix(*components,g['gate'])[0]
    return difference(*tails(g,n,xreset),*tails(g,n+1,xreset))


def difference(sn,fn,sp,fp):
    cdf=fn>-.69
    out=np.empty(len(fn))
    with np.errstate(divide='ignore',invalid='ignore'):
        out[cdf]=sp[cdf]+np.log(-np.expm1(np.minimum(0.,sn[cdf]-sp[cdf])))
        out[~cdf]=fn[~cdf]+np.log(-np.expm1(np.minimum(0.,fp[~cdf]-fn[~cdf])))
    return out


def reset_fit(g,n,w):
    def f(x):return float(-w@logprob(g,n,x))
    xx=np.linspace(.05,2.25,65);vv=np.array([f(x) for x in xx]);idx=int(vv.argmin())
    allc=[(float(xx[idx]),float(vv[idx]))]
    for j in range(1,len(xx)-1):
        if vv[j]<vv[j-1] and vv[j]<vv[j+1]:
            res=minimize_scalar(f,bounds=(xx[j-1],xx[j+1]),method='bounded',options={'xatol':1e-10})
            allc.append((float(res.x),float(res.fun)))
    x,l=min(allc,key=lambda t:t[1])
    return dict(reset_margin=x,reset_voltage_mV=-40-20*x,train_nll=l,boundary=x in (.05,2.25),
                grid_nll=vv.tolist(),grid_x=xx.tolist())


def countfit(g,shape,w):
    P=g['P'];y=g['c']
    def obj(b):
        eta=P@b
        with np.errstate(over='raise'):mean=np.exp(eta)
        if np.isinf(shape):loss=mean-y*eta+gammaln(y+1);gr=mean-y;curv=mean
        else:
            r=shape;den=r+mean
            loss=gammaln(y+1)+gammaln(r)-gammaln(y+r)+(r+y)*np.logaddexp(np.log(r),eta)-r*np.log(r)-y*eta
            gr=r*(mean-y)/den;curv=r*(mean/den)*((r+y)/den)
        return w@loss,(w*gr)@P,P.T@((w*curv)[:,None]*P)
    init=np.r_[np.log(w@y),np.zeros(P.shape[1]-1)]
    b,h=newton(obj,init);return b,h


def basic_score(g,b,shape,n):
    mean=np.exp(g['P']@b)
    dist=poisson(mean) if np.isinf(shape) else nbinom(shape,shape/(shape+mean))
    return dist.logpmf(n),mean,dist.sf(1),dist.sf(2)


def stats(n,lp,mean,f2,f3):
    return dict(nll=float(-lp.mean()),windows=len(n),observed=int(n.sum()),expected=float(mean.sum()),
                multi=int((n>=2).sum()),multi_expected=float(f2.sum()),triple=int((n>=3).sum()),triple_expected=float(f3.sum()),
                multi_brier=float(np.mean((f2-(n>=2))**2)),triple_brier=float(np.mean((f3-(n>=3))**2)))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','gamma','double-bond','data','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args();read=lambda f:json.loads(f.read_text())
    prior=read(a.gamma)['fits'];bond=read(a.double_bond);power=read(a.prices)['1']['arms']['full']
    obs=read(a.data);dd={d:arrays(v) for d,v in obs.items()};grp=combine(dd)
    pp=module('full80ms_physical_prices',a.pde_component);pr=pp.reference(a.pricing)
    cap=max(2.25,grp['x'].max());old=read(a.frozen)['fits'] if a.frozen else None
    costs={};by={'crossing':{},'official':{}};fits={}
    for name,key,fin,arm,typ in [('gamma_bond','bond',family(pp),bond['arms']['full'],'gamma'),
                        ('gamma_power','power',pp,power,'gamma'),('double_bond','full',family(pp),bond['arms']['full'],'double')]:
        mo=(prior if typ=='gamma' else bond['fits'])[key];mo=mo['starts'][mo['best']]
        geometry=chart(fin,pr,arm,cap)
        group=geom_data(grp,geometry,arm,mo,typ)
        fits[name]=old[name] if old else reset_fit(group,grp['c'],grp['w'])
        x=fits[name]['reset_margin'];data={d:geom_data(g,geometry,arm,mo,typ) for d,g in dd.items()}
        for label,yk in [('crossing','c'),('official','official')]:
            by[label][name]={}
            for d,g in dd.items():
                z=data[d];n=g[yk];lp=logprob(z,n,x)
                probs=np.stack([np.exp(tails(z,k,x)[1]) for k in range(1,NMAX+1)])
                if np.any(np.diff(probs,axis=0)>2e-10):raise ValueError('nonmonotone count tails')
                by[label][name][d]=stats(n,lp,probs.sum(0),probs[1],probs[2])
    if old:fits['nb_grid']=old['nb_grid']
    else:
        ids=list(dd);group=np.concatenate([np.full(len(v['c']),j) for j,v in enumerate(dd.values())])
        options={}
        for r in SHAPES:
            b,h=countfit(grp,r,grp['w']);cv={}
            for j,donor in enumerate(ids):
                w=grp['w'].copy();w[group==j]=0;w/=w.sum();theta,_=countfit(grp,r,w)
                lp,*_=basic_score(dd[donor],theta,r,dd[donor]['c']);cv[donor]=float(-lp.mean())
            options[str(r)]=dict(theta=b.tolist(),training_trace=h,leave_one_donor=cv,mean_cv=float(np.mean(list(cv.values()))))
        fits['nb_grid']=dict(options=options,selected=min(options,key=lambda s:options[s]['mean_cv']))
    for name,r in [('poisson','inf'),('nb',fits['nb_grid']['selected'])]:
        theta=np.array(fits['nb_grid']['options'][r]['theta'])
        for label,yk in [('crossing','c'),('official','official')]:
            by[label][name]={d:stats(g[yk],*basic_score(g,theta,float(r),g[yk])) for d,g in dd.items()}
    summaries={};gaps={}
    for label,models in by.items():
        summaries[label]={};gaps[label]={};full=models['gamma_bond']
        for model,rows in models.items():
            v={k:float(np.mean([x[k] for x in rows.values()])) for k in ('nll','multi_brier','triple_brier')}
            v.update({k:sum(x[k] for x in rows.values()) for k in ('windows','observed','expected','multi','multi_expected','triple','triple_expected')})
            summaries[label][model]=v;gaps[label][model]={k:diff([s[k] for s in full.values()],[rows[d][k] for d in full]) for k in ('nll','multi_brier','triple_brier')}
    a.output.write_text(json.dumps(dict(fits=fits,by_donor=by,summary=summaries,gamma_bond_minus=gaps),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
