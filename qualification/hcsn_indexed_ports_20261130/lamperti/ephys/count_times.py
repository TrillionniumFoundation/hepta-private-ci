"""Ordered-event likelihoods under persistent Gamma precision or a Gamma-distributed refractory rate."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import betainc,betaincc,gammainc,gammaincc,gammaln
from real_counts import (PERIOD,REF,SHAPES,arrays,chart,combine,diff,difference,family,geom_data,
                        logprob,logtails,module,newton)


def cycle_times(events,T,r):
    if not events:return np.array([]),T
    ts=np.asarray(events)
    gaps=np.diff(np.r_[0.,ts]);gaps[1:]-=r
    if np.any(gaps<=0) or ts[-1]>T or ts[0]<=0:raise ValueError('events outside absorbing-refractory support')
    return gaps,max(0.,T-ts[-1]-r)


def ordered(d0,dr,m,b,k,T,r,events):
    gaps,end=cycle_times(events,T,r);n=len(gaps)
    if not n:return float(logtails(d0,m,b,k,T)[0])
    d=np.r_[d0,np.full(n-1,dr)]
    a=k+n/2;c=b+np.sum((d+m*gaps)**2/(2*gaps))
    logp=np.sum(np.log(d)-.5*np.log(2*np.pi)-1.5*np.log(gaps))
    logp+=k*np.log(b)-a*np.log(c)+gammaln(a)-gammaln(k)
    if end>0:logp+=float(logtails(dr,m,c,a,end)[0])
    return float(logp)


def exposures(rows):
    cnt=[];A=[]
    for ts in rows:
        gg,end=cycle_times(ts,PERIOD,REF);cnt.append(len(gg));A.append(sum(gg)+end)
    return np.array(cnt),np.array(A)


def rate_nll(eta,n,A,alpha):
    if np.isinf(alpha):
        mean=np.exp(eta)*A
        return mean-n*eta,mean-n,mean
    loga=np.log(alpha);lmu=np.log(A)+eta
    h=np.logaddexp(loga,lmu);q=np.exp(lmu-h)
    cost=(alpha+n)*h-n*eta-alpha*loga-gammaln(alpha+n)+gammaln(alpha)
    return cost,(alpha+n)*q-n,(alpha+n)*q*(1-q)


def rate_fit(P,n,A,w,alpha):
    def fun(coef):
        with np.errstate(over='raise'):loss,grad,hess=rate_nll(P@coef,n,A,alpha)
        return w@loss,(w*grad)@P,P.T@((w*hess)[:,None]*P)
    return newton(fun,np.r_[np.log((w@n)/(w@A)),np.zeros(P.shape[1]-1)])


def exp_tails(eta,n,alpha):
    d=np.broadcast_to(n,eta.shape);t=PERIOD-(d-1)*REF;ok=(d>0)&(t>0)
    s=np.ones(d.shape);f=np.zeros(d.shape);s[d<=0]=0.;f[d<=0]=1.
    mu=t[ok]*np.exp(eta[ok]);y=d[ok]
    if np.isinf(alpha):
        s[ok]=gammaincc(y,mu);f[ok]=gammainc(y,mu)
    else:
        z=mu/(alpha+mu)
        s[ok]=betaincc(y,alpha,z);f[ok]=betainc(y,alpha,z)
    with np.errstate(divide='ignore'):return np.log(s),np.log(f)


def compare(logseq,logcount,n):
    full=-np.mean(logseq);count=-np.mean(logcount);ism=n>=2
    return dict(joint=float(full),count=float(count),conditional=float(full-count),
                multi_windows=int(ism.sum()),events=int(n.sum()),windows=int(len(n)),
                multi_conditional=float(np.mean(logcount[ism]-logseq[ism])) if ism.any() else None)


def main():
    ap=argparse.ArgumentParser()
    for s in ('data','output','pricing','pde-component','debt','gamma','reset'):ap.add_argument('--'+s,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args();read=lambda s:json.loads(s.read_text())
    raw=read(a.data);dd={d:arrays(v) for d,v in raw.items()};rows={d:[r[5] for r in v['rows']] for d,v in raw.items()}
    details={d:exposures(w) for d,w in rows.items()};g=combine(dd);P=g['P'];w=g['w']
    n=np.concatenate([p[0] for p in details.values()]);A=np.concatenate([p[1] for p in details.values()])
    grp=np.concatenate([np.full(len(dd[d]['c']),i) for i,d in enumerate(dd)])
    if a.frozen:fit=read(a.frozen)['fitted']
    else:
        members={}
        for alpha in SHAPES:
            b,h=rate_fit(P,n,A,w,alpha);cv={}
            for j,d in enumerate(dd):
                ww=w.copy();ww[grp==j]=0;ww/=ww.sum();bb,_=rate_fit(P,n,A,ww,alpha)
                cv[d]=float(rate_nll(dd[d]['P']@bb,*details[d],alpha)[0].mean())
            members[str(alpha)]=dict(theta=b.tolist(),cv=cv,mean_cv=float(np.mean(list(cv.values()))),history=h)
        fit={'members':members,'selected':min(members,key=lambda s:members[s]['mean_cv'])}
    selected=fit['selected'];b=np.array(fit['members'][selected]['theta']);alpha=float(selected)
    debt=read(a.debt);arm=debt['arms']['full'];gg=read(a.gamma)['fits']['bond'];par=gg['starts'][gg['best']]
    reset=read(a.reset)['fits'];xr=reset['gamma_bond']['reset_margin'];no=reset['nb_grid']['selected']
    nbtheta=np.array(reset['nb_grid']['options'][no]['theta']);nbalpha=float(no)
    pp=module('order_pricing_kernel',a.pde_component);pr=pp.reference(a.pricing)
    ch=chart(family(pp),pr,arm,max(2.25,g['x'].max()))
    by={k:{} for k in ('gamma_bond','refractory_rate','nb')}
    short=0;official_n=0
    for d,x in dd.items():
        n,A=details[d];eta=x['P']@b;phys=geom_data(x,ch,arm,par,'gamma');Dr=phys['z'](xr)/phys['root']
        ls=np.array([ordered(ini,dr,m,be,phys['k'],PERIOD,REF,ts) for ini,dr,m,be,ts in zip(phys['d'],Dr,phys['m'],phys['beta'],rows[d])])
        by['gamma_bond'][d]=compare(ls,logprob(phys,n,xr),n)
        lseq=-rate_nll(eta,n,A,alpha)[0];lc=difference(*exp_tails(eta,n,alpha),*exp_tails(eta,n+1,alpha))
        by['refractory_rate'][d]=compare(lseq,lc,n)
        E=x['P']@nbtheta-np.log(PERIOD);lseq=-rate_nll(E,n,np.full(n.shape,PERIOD,dtype=float),nbalpha)[0]
        logcnt=lseq+n*np.log(PERIOD)-gammaln(n+1)
        by['nb'][d]=compare(lseq,logcnt,n)
        for row in raw[d]['rows']:
            of=row[6];official_n+=len(of);short+=int(np.any(np.diff(of)<=REF))
    summary={};delta={}
    for model,metrics in by.items():
        summary[model]={};delta[model]={}
        for k in ('joint','count','conditional','multi_conditional'):
            ids=[d for d,z in metrics.items() if z[k] is not None];v=[metrics[d][k] for d in ids]
            summary[model][k]=float(np.mean(v)) if ids else None
            delta[model][k]=diff([by['gamma_bond'][d][k] for d in ids],v) if ids else None
    stats=dict(donors=len(dd),windows=len(g['x']),events=int(sum(z[0].sum() for z in details.values())),
               multi_windows=int(sum((z[0]>=2).sum() for z in details.values())),
               multi_donors=sum(1 for z in details.values() if (z[0]>=2).any()),official=official_n,official_short_windows=short)
    a.output.write_text(json.dumps(dict(fitted=fit,by=by,summary=summary,gamma_minus=delta,stats=stats),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
