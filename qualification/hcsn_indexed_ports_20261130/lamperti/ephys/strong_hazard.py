"""Equal-input time-varying hazards with integrated exposure and a separate two-component survivor model."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from conditional_newton import diff
from two_mode import gatefit,logmix
from coarsened_fit import H

LAMS=(1e-4,.001,.01,.1)
STATE={}
TIME=np.array([-.75,-.25,.25,.75]);TIME/=np.sqrt(np.mean(TIME**2))
QUAD=TIME**2-1;QUAD/=np.sqrt(np.mean(QUAD**2))
CUB=TIME**3-TIME*np.mean(TIME**4);CUB/=np.sqrt(np.mean(CUB**2))


def raw(rec):
    a=np.asarray(rec['rows'],float);x,i,s,t,ev,y,_,v2,v8=a.T
    P=np.c_[np.ones(len(t)),i,s,i*s,x-1,(x-1)**2,v2,v8]
    return dict(P=P,t=t,event=ev.astype(bool),x=x,y=y)


def join(data):
    z={k:np.concatenate([v[k] for v in data.values()]) for k in next(iter(data.values()))}
    z['w']=np.concatenate([np.full(len(v['t']),1/len(data)/len(v['t'])) for v in data.values()])
    return z


def features(P,name):
    n=len(P);base=P[:,1:];eye=np.broadcast_to(np.eye(4)[None,:,:],(n,4,4))
    va=np.broadcast_to(base[:,None,:],(n,4,7))
    inc=[eye,va]
    if name in ('ph22','ph32'):inc.append(va*TIME[None,:,None])
    if name=='ph22':inc.append(va[:,:,[3,4,5,6]]*QUAD[None,:,None])
    if name=='ph32':inc.extend([va*QUAD[None,:,None],va*CUB[None,:,None]])
    D=np.concatenate(inc,axis=2)
    assert D.shape[-1]==int(name[2:])
    return D


def poisson_arrays(g,name):
    D=features(g['P'],name);T=g['t'];J=np.clip(np.ceil(T/5).astype(int)-1,0,3)
    exposure=np.clip(T[:,None]-np.arange(4)*5,0.,5.)
    counts=np.zeros_like(exposure);counts[np.arange(len(T)),J]=g['event']
    return D,exposure,counts


def newton(fun,b,positive=None):
    hist=[]
    for it in range(100):
        loss,grad,Hess=fun(b)
        hist.append([float(loss),float(abs(grad).max())])
        if abs(grad).max()<3e-9:break
        step=np.linalg.solve(Hess,grad)
        for j in range(55):
            f=2.**-j;c=b-f*step
            if positive is not None and c[positive]<=0:continue
            try:value=fun(c)[0]
            except (FloatingPointError,ValueError):continue
            if np.isfinite(value) and value<=loss-1e-4*f*(grad@step)+2e-14:break
        else:raise ValueError('convex time model backtracking')
        b=c
    if hist[-1][1]>1e-7:raise ValueError(('nonconverged time model',hist[-1]))
    return b,hist


def fit_poisson(arr,w,penalty,init=None):
    D,ex,ev=arr;d=D.shape[2];P=D.reshape(-1,d);u=(w[:,None]*ex).ravel();cnt=(w[:,None]*ev).ravel()
    g0=cnt@P
    reg=np.diag(np.r_[np.zeros(4),np.full(7,1e-4),np.full(d-11,penalty)])
    reg[:4,:4]=penalty*(np.eye(4)-np.ones((4,4))/4)
    def objective(b):
        eta=P@b
        with np.errstate(over='raise'):z=u*np.exp(eta)
        return z.sum()-g0@b+.5*(reg@b)@b,z@P-g0+reg@b,P.T@(z[:,None]*P)+reg
    init=np.r_[np.repeat(np.log(cnt.sum()/u.sum()),4),np.zeros(d-4)] if init is None else init
    return newton(objective,init)


def poisson_score(b,arr,g):
    D,ex,ev=arr;E=(D@b);rate=np.exp(E)
    ll=(ex*rate-ev*E).sum(1);S=-5*rate.sum(1);F=np.log(-np.expm1(S))
    return ll,np.where(g['event'],-F,-S),-np.expm1(S)


def training_arm(name):
    g,donor,ids=STATE['g'],STATE['donor'],STATE['ids'];arr=poisson_arrays(g,name)
    out={}
    for lam in LAMS:
        b,h=fit_poisson(arr,g['w'],lam)
        cv={}
        for idx,don in enumerate(ids):
            mask=donor==idx;ww=g['w'].copy();ww[mask]=0;ww/=ww.sum()
            bb,_=fit_poisson(arr,ww,lam,b)
            # Use held donor's full event and censoring NLL, never its future end voltage.
            avec=tuple(v[mask] for v in arr);gg={'event':g['event'][mask]}
            cv[don]=float(poisson_score(bb,avec,gg)[0].mean())
        out[str(lam)]=dict(theta=b.tolist(),train_trace=h,donor_validation=cv,cv=float(np.mean(list(cv.values()))))
    best=min(out,key=lambda s:out[s]['cv'])
    return name,dict(selected=best,options=out)


def weibull_fit(g):
    P=g['P'];w=g['w'];ev=g['event'];logt=np.log(g['t']/H);design=np.c_[P,logt]
    penalty=np.r_[0.,np.full(P.shape[1]-1,1e-4),0.]
    def obj(q):
        k=q[-1];eta=design@q
        with np.errstate(over='raise'):R=np.exp(eta)
        lp=eta+np.log(k)-np.log(H)-logt
        value=w@(R-ev*lp)+.5*(q*penalty)@q
        G=w*(R-ev);grad=G@design+penalty*q;grad[-1]-=(w@ev)/k
        h=design.T@((w*R)[:,None]*design)+np.diag(penalty);h[-1,-1]+=(w@ev)/k**2
        return value,grad,h
    x=np.r_[np.log((w@ev)/(w@(g['t']/H))),np.zeros(P.shape[1]-1),1.]
    q,h=newton(obj,x,-1);return dict(theta=q.tolist(),trace=h)


def weibull_score(g,p):
    q=np.array(p['theta']);k=q[-1];logt=np.log(g['t']/H);logR=g['P']@q[:-1]+k*logt
    t=np.exp(logR)-g['event']*(logR+np.log(k)-np.log(H)-logt)
    logS=-np.exp(g['P']@q[:-1]);F=-np.expm1(logS)
    return t,np.where(g['event'],-np.log(F),-logS),F


def endpoint_fit(g):
    a=~g['event'];P=g['P'][a];y=np.log(g['y'][a]/g['x'][a]);w=g['w'][a];w=w/w.sum()
    def reg(z):
        b=np.linalg.solve(P.T@(z[:,None]*P),P.T@(z*y))
        return b,max(.001,float(np.sqrt(z@((y-P@b)**2)/z.sum())))
    beta,sd=reg(w)
    def l(b,s):
        return -.5*(np.log(2*np.pi)+((y-P@b)/s)**2)-np.log(s)
    starts=[]
    for s1,s2,frac in [(.5,2,.2),(.25,1.6,.35),(.75,3,.1)]:
        b1,b2=beta.copy(),beta.copy();s1*=sd;s2*=sd
        gate=np.r_[np.log(frac/(1-frac)),np.zeros(P.shape[1]-1)]
        last=np.inf;stable=0
        for it in range(1501):
            log,r=logmix(l(b1,s1),l(b2,s2),P@gate)
            loss=float(-w@log+.5e-4*(gate[1:]@gate[1:]))
            if loss>last+1e-9:raise ValueError('endpoint EM increased')
            stable=stable+1 if last-loss<1e-9 else 0
            if stable>=3 or it==1500:break
            last=loss;b1,s1=reg(w*(1-r));b2,s2=reg(w*r);gate=gatefit(P,gate,w,r)
        starts.append(dict(beta=[b1.tolist(),b2.tolist()],sd=[s1,s2],gate=gate.tolist(),objective=loss,
                           iterations=it,converged=stable>=3))
    return dict(starts=starts,best=int(np.argmin([v['objective'] for v in starts])))


def endpoint_score(g,f):
    v=f['starts'][f['best']];idx=~g['event'];y=g['y'][idx];P=g['P'][idx]
    target=np.log(y/g['x'][idx])
    logd=[-.5*(np.log(2*np.pi)+((target-P@np.array(b))/s)**2)-np.log(s) for b,s in zip(v['beta'],v['sd'])]
    log,_=logmix(*logd,P@np.array(v['gate']))
    return -log+np.log(y)


def main():
    ap=argparse.ArgumentParser()
    for k in ['data','physics','output']:ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path);a=ap.parse_args()
    r=lambda f:json.loads(f.read_text());dd={d:raw(v) for d,v in r(a.data).items()};g=join(dd)
    if a.frozen:fit=r(a.frozen)['fits']
    else:
        ids=list(dd);donor=np.concatenate([np.full(len(v['t']),i) for i,v in enumerate(dd.values())]);STATE.update(g=g,donor=donor,ids=ids)
        with ProcessPoolExecutor(3,mp_context=mp.get_context('fork')) as pool:fit=dict(pool.map(training_arm,['ph11','ph22','ph32']))
        fit['weibull']=weibull_fit(g);fit['endpoint']=endpoint_fit(g)
    physical=r(a.physics)['by_donor'];out={};summary={};gaps={}
    for name in ['ph11','ph22','ph32','weibull','constant']:
        rows={}
        for d,v in dd.items():
            if name.startswith('ph'):
                best=fit[name]['options'][fit[name]['selected']];theta=np.array(best['theta'])
                t,b,p=poisson_score(theta,poisson_arrays(v,name),v);time=float(t.mean());binary=float(b.mean());pred=float(p.sum())
            elif name=='weibull':
                t,b,p=weibull_score(v,fit[name]);time=float(t.mean());binary=float(b.mean());pred=float(p.sum())
            else:
                c=physical['factorized_rich'][d];time=c['time'];binary=c['binary'];pred=c['predicted']
            end=endpoint_score(v,fit['endpoint'])
            rows[d]=dict(time=time,binary=binary,unified=float(time+end.sum()/len(v['t'])),alive_endpoint=float(end.mean()),
                         predicted=pred,hits=int(v['event'].sum()),windows=len(v['t']))
        out[name]=rows
    full=physical['full_rich'];out['physical']=full
    for name,rows in out.items():
        summary[name]={k:float(np.mean([s[k] for s in rows.values()])) for k in ('unified','time','binary','alive_endpoint')}
        summary[name].update({k:sum(s[k] for s in rows.values()) for k in ('predicted','windows','hits')})
        gaps[name]={k:diff([v[k] for v in full.values()],[rows[d][k] for d in full]) for k in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(fits=fit,by_donor=out,summary=summary,physical_minus=gaps),
                                  separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
