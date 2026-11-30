"""Closed finite-horizon odds heads and a causal posterior updated only on completed sweeps."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.special import expit,gammaln,logsumexp,xlogy
from scipy.stats import nbinom,poisson
from real_counts import SHAPES,arrays,chart,combine,diff,family,geom_data,logprob,module,newton,tails
from post_spike import tilt_fit

LAM=.01
WIDTHS=(0.,.5,1.,2.,4.,8.)
PRIOR=np.log([.25,.5,.25])
ARMS=('physical','nb','logistic')


def data_parts(raw,pp,pr,arm,par,xr):
    dd={d:arrays(v) for d,v in raw.items()};g=combine(dd);ch=chart(family(pp),pr,arm,max(2.25,max(g['x'])))
    for d,v in dd.items():
        ph=geom_data(v,ch,arm,par,'gamma');n=v['c']
        s,f=tails(ph,1,xr);f2=tails(ph,2,xr)[1]
        # All positive-count probabilities use the same conditional path law.
        t=np.stack([np.exp(tails(ph,j,xr)[1]-f) for j in range(1,41)])
        v['phys']=dict(offset=f-s,cf2=np.exp(f2-f),cmean=t.sum(0),clog=np.where(n>0,logprob(ph,n,xr)-f,0.))
        v['sweep']=np.array([r[7] for r in raw[d]['rows']],int)
    return dd


def nb_objective(P,n,w,r,theta):
    eta=P@theta
    if np.isinf(r):
        with np.errstate(over='raise'):u=np.exp(eta)
        loss=u-n*eta+gammaln(n+1);g=u-n;h=u
    else:
        L=np.logaddexp(np.log(r),eta);q=np.exp(eta-L)
        loss=gammaln(n+1)+gammaln(r)-gammaln(n+r)+(n+r)*L-r*np.log(r)-n*eta
        g=(r+n)*q-n;h=(r+n)*q*(1-q)
    ridge=np.r_[0.,np.full(P.shape[1]-1,LAM)]
    return w@loss+.5*theta@(ridge*theta),(g*w)@P+ridge*theta,P.T@((w*h)[:,None]*P)+np.diag(ridge)


def nb_fit(dd,r):
    keys=list(dd);P=np.concatenate([dd[d]['P'] for d in keys]);n=np.concatenate([dd[d]['c'] for d in keys])
    w=np.concatenate([np.full(len(dd[d]['c']),1/len(dd)/len(dd[d]['c'])) for d in keys])
    return newton(lambda t:nb_objective(P,n,w,r,t),np.r_[np.log(w@n),np.zeros(P.shape[1]-1)])[0]


def nbparts(v,theta,r):
    eta=v['P']@theta;mu=np.exp(eta);n=v['c']
    if np.isinf(r):s=-mu;D=poisson(mu)
    else:s=-r*np.log1p(mu/r);D=nbinom(r,expit(np.log(r)-eta))
    f=np.log(-np.expm1(s));lc=D.logpmf(n)
    return dict(offset=f-s,cf2=np.exp(D.logsf(1)-f),cmean=mu/np.exp(f),clog=np.where(n>0,lc-f,0.),cost=float(-lc.mean()))


def cold(dd,arm,nbtheta,r):
    maps={d:(v['phys'] if arm=='physical' else nbparts(v,nbtheta,r)) for d,v in dd.items()}
    if arm=='logistic':maps={d:dict(m,offset=np.zeros_like(m['offset'])) for d,m in maps.items()}
    return maps


def gettheta(dd,maps):
    P=np.concatenate([v['P'] for v in dd.values()]);y=np.concatenate([v['c']>0 for v in dd.values()])
    off=np.concatenate([maps[d]['offset'] for d in dd])
    w=np.concatenate([np.full(len(v['c']),1/len(v['c'])/len(dd)) for v in dd.values()])
    return tilt_fit(P,y,off,w,LAM)[0]


def scoring(v,mp,theta,s,style,brief=False):
    y=v['c']>0;loc=mp['offset']+v['P']@theta;state=PRIOR.copy();seen=False
    scale=0. if style=='cold' else s;op=loc[:,None]+scale*np.array([-1.,0.,1.])
    lq=-np.logaddexp(0.,-op);ln=-np.logaddexp(0.,op);output=np.empty(len(y));logp=np.empty(len(y));class0=np.zeros(len(y),bool)
    joint=0.
    for sw in np.unique(v['sweep']):
        ix=v['sweep']==sw;lp=np.where(y[ix,None],lq[ix],ln[ix]);block=lp.sum(0)
        output[ix]=np.exp(logsumexp(lq[ix]+state,axis=1));logp[ix]=logsumexp(lp+state,axis=1);class0[ix]=not seen
        marginal=logsumexp(state+block);joint+=marginal
        if style=='adaptive':state=state+block-marginal
        seen|=y[ix].any()
    if brief:return float(-np.mean(logp))
    out=dict(binary=float(-np.mean(logp)),brier=float(np.mean((output-y)**2)),count=float(-np.mean(logp+mp['clog'])),
             sweep_joint_binary_per_window=float(-joint/len(y)),sweep_joint_count_per_window=float(-(joint+mp['clog'].sum())/len(y)),
             positive_count=float(-mp['clog'][y].mean()) if y.any() else None,first_pred=float(output.sum()),first=int(y.sum()),
             repeat_pred=float((output*mp['cf2']).sum()),repeat=int((v['c']>=2).sum()),count_pred=float((output*mp['cmean']).sum()),
             count_observed=int(v['c'].sum()),windows=len(y),sweeps=len(np.unique(v['sweep'])),last_posterior=np.exp(state).tolist())
    for tag,mask in [('early',class0),('after',~class0)]:
        out[tag+'_n']=int(mask.sum());out[tag+'_loss']=float(-logp[mask].mean()) if mask.any() else None
    return out


def train(dd):
    ids=sorted(dd,key=lambda d:hashlib.sha256(('hcsn-sweep-fold:'+d).encode()).hexdigest());fold={d:j%6 for j,d in enumerate(ids)}
    folds=[({d:v for d,v in dd.items() if fold[d]!=j},{d:v for d,v in dd.items() if fold[d]==j}) for j in range(6)]
    opts={};coefs={}
    for r in SHAPES:
        cv={};coeff=[]
        for tr,va in folds:
            t=nb_fit(tr,r);coeff.append(t)
            cv.update({d:nbparts(v,t,r)['cost'] for d,v in va.items()})
        opts[str(r)]=dict(cv_nll=float(np.mean(list(cv.values()))),by=cv);coefs[str(r)]=coeff
    key=min(opts,key=lambda k:opts[k]['cv_nll']);r=float(key);nbtheta=nb_fit(dd,r)
    heads={}
    for arm in ARMS:
        scores={str(s):{} for s in WIDTHS}
        for j,(tr,va) in enumerate(folds):
            t=coefs[key][j];theta=gettheta(tr,cold(tr,arm,t,r));mv=cold(va,arm,t,r)
            for s in WIDTHS:
                scores[str(s)].update({d:scoring(v,mv[d],theta,s,'adaptive',brief=True) for d,v in va.items()})
        avg={k:float(np.mean(list(v.values()))) for k,v in scores.items()}
        selected=min(avg,key=avg.get);theta=gettheta(dd,cold(dd,arm,nbtheta,r))
        heads[arm]=dict(theta=theta.tolist(),width=float(selected),cv=avg)
    return dict(fold=fold,nb_shape=r if np.isfinite(r) else 'inf',nbtheta=nbtheta.tolist(),nb_grid=opts,heads=heads)


def summarize(by):
    sums={'first','first_pred','repeat','repeat_pred','count_observed','count_pred','windows','sweeps','early_n','after_n'}
    summary={}
    for k,sets in by.items():
        all_keys=next(iter(sets.values())).keys()
        summary[k]={}
        for tag in all_keys:
            if tag=='last_posterior':continue
            xv=[v[tag] for v in sets.values() if v[tag] is not None]
            summary[k][tag]=sum(xv) if tag in sums else (float(np.mean(xv)) if xv else None)
    return summary


def main():
    a=argparse.ArgumentParser()
    for name in ('pricing','pde-component','debt','gamma','reset','limited','output'):a.add_argument('--'+name,type=Path,required=True)
    a.add_argument('--data',type=Path,required=True,nargs='+');a.add_argument('--frozen',type=Path);z=a.parse_args();read=lambda p:json.loads(p.read_text())
    raw={}
    for p in z.data:
        src=read(p)
        if set(raw)&set(src):raise ValueError('donors overlap')
        raw.update(src)
    pp=module('sweep_price',z.pde_component);pr=pp.reference(z.pricing);arm=read(z.debt)['arms']['full']
    gamma=read(z.gamma)['fits']['bond'];par=gamma['starts'][gamma['best']];xr=read(z.reset)['fits']['gamma_bond']['reset_margin']
    dd=data_parts(raw,pp,pr,arm,par,xr)
    fit=read(z.frozen)['fitted'] if z.frozen else train(dd)
    r=float(fit['nb_shape']);nt=np.array(fit['nbtheta']);by={}
    for arm in ARMS:
        mp=cold(dd,arm,nt,r);h=fit['heads'][arm];theta=np.array(h['theta']);s=h['width']
        for style in ('cold','prior','adaptive'):
            by[arm+'_'+style]={d:scoring(v,mp[d],theta,s,style) for d,v in dd.items()}
    lim=np.array(read(z.limited)['calibration']['context']['theta'])
    for name,t in [('physical_limited',lim),('physical_raw',np.zeros(8))]:
        by[name]={d:scoring(v,v['phys'],t,0.,'cold') for d,v in dd.items()}
    summary=summarize(by);contrast={}
    for name,rows in by.items():
        contrast[name]={}
        for metric in ('binary','count','brier','sweep_joint_binary_per_window','positive_count','early_loss','after_loss'):
            ids=[d for d,v in rows.items() if v[metric] is not None]
            contrast[name][metric]=diff([by['physical_adaptive'][d][metric] for d in ids],[rows[d][metric] for d in ids]) if ids else None
    out=dict(fitted=fit,summary=summary,physical_adaptive_minus=contrast,by=by,total_donors=len(dd))
    z.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
