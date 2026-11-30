"""Observe a real first spike, update its latent precision, and score the entire remainder."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import expit,gammaln
from count_times import PERIOD,REF,cycle_times,ordered,rate_nll
from real_counts import (arrays,basic_score,chart,combine,diff,family,geom_data,logprob,logtails,
                        module,newton,tails)


def hitlog(d,m,b,k,t):
    cost=(d+m*t)**2/(2*t)
    return (np.log(d)-.5*np.log(2*np.pi)-1.5*np.log(t)+k*np.log(b)
            +gammaln(k+.5)-gammaln(k)-(k+.5)*np.log(b+cost))


def refreshed(d,dr,m,b,k,events):
    gaps,end=cycle_times(events,PERIOD,REF)
    distances=np.r_[d,np.full(len(gaps)-1,dr)]
    out=np.sum(hitlog(distances,m,b,k,gaps))
    if end>0:out+=float(logtails(dr,m,b,k,end)[0])
    return out


def tilt_fit(P,y,logit,w,lam):
    penalty=np.r_[0.,np.full(P.shape[1]-1,lam)]
    def objective(b):
        z=P@b+logit;q=expit(z);h=w*q*(1-q)
        return w@(np.logaddexp(0.,z)-y*z)+.5*b@(penalty*b),(w*(q-y))@P+penalty*b,P.T@(h[:,None]*P)+np.diag(penalty)
    return newton(objective,np.zeros(P.shape[1]))


def slot():
    return dict(loss=[],brier=[],binary=[],predicted=[],repeat=[],multiplicity=[])


def populate(dst,joint,ls,lf,n):
    q=np.exp(lf);y=n>=2;dst['loss'].append(float(-joint));dst['brier'].append(float((q-y)**2))
    dst['binary'].append(float(-lf if y else -ls));dst['predicted'].append(float(q))
    dst['repeat'].append(int(y));dst['multiplicity'].append(n)


def finish(v):
    n=len(v['loss'])
    if not n:return None
    out={k:float(np.mean(v[k])) for k in ('loss','brier','binary')}
    out.update(windows=n,predicted=float(sum(v['predicted'])),repeat=sum(v['repeat']))
    for region in ('just_one','multi'):
        select=np.asarray(v['multiplicity'])==1 if region=='just_one' else np.asarray(v['multiplicity'])>=2
        out[region]=float(np.asarray(v['loss'])[select].mean()) if select.any() else None
    return out


def main():
    a=argparse.ArgumentParser()
    for k in ('data','pricing','pde-component','debt','gamma','reset','refractory','output'):a.add_argument('--'+k,type=Path,required=True)
    a.add_argument('--frozen',type=Path);z=a.parse_args();read=lambda x:json.loads(x.read_text())
    raw=read(z.data);dd={d:arrays(v) for d,v in raw.items()};g=combine(dd)
    pp=module('posterior_price',z.pde_component);pr=pp.reference(z.pricing);debt=read(z.debt);arm=debt['arms']['full']
    chart0=chart(family(pp),pr,arm,max(2.25,np.max(g['x'])));gamma=read(z.gamma)['fits']['bond'];par=gamma['starts'][gamma['best']]
    reset=read(z.reset)['fits'];xr=reset['gamma_bond']['reset_margin'];nb=reset['nb_grid'];nbq=nb['selected'];nbt=np.array(nb['options'][nbq]['theta'])
    baseline=read(z.refractory)['fitted'];alpha=float(baseline['selected']);bt=np.array(baseline['members'][baseline['selected']]['theta'])
    if np.isinf(alpha):raise ValueError('this conditional implementation uses the frozen finite Gamma shape')
    ph={d:geom_data(v,chart0,arm,par,'gamma') for d,v in dd.items()}
    first=[tails(p,1,xr) for p in ph.values()];ls,lf=(np.concatenate([q[i] for q in first]) for i in (0,1))
    if z.frozen:fit=read(z.frozen)['calibration']
    else:
        fit={}
        for k,j,lam in [('intercept',1,0.),('context',8,.1)]:
            b,h=tilt_fit(g['P'][:,:j],g['c']>0,lf-ls,g['w'],lam)
            fit[k]=dict(theta=b.tolist(),training_history=h,penalty=lam)
    by={k:{} for k in ('persistent','refreshed','refractory_rate')};cal={k:{} for k in ('raw','intercept','context','nb')}
    for donor,v in dd.items():
        p=ph[donor];events=[r[5] for r in raw[donor]['rows']];n=v['c'];Eta=v['P']@bt
        d=p['d'];dr=p['z'](xr)/p['root'];k=p['k'];bucket={k:slot() for k in by};seq=[]
        for j,ts in enumerate(events):
            m=p['m'][j];b=p['beta'][j];d0=d[j];D=dr[j]
            full=ordered(d0,D,m,b,k,PERIOD,REF,ts);seq.append(full)
            if not ts:continue
            f0=hitlog(d0,m,b,k,ts[0]);avail=max(0.,PERIOD-ts[0]-REF)
            post=b+(d0+m*ts[0])**2/(2*ts[0])
            ps,pf=logtails(D,m,post,k+.5,avail) if avail else (0.,-np.inf)
            rs,rf=logtails(D,m,b,k,avail) if avail else (0.,-np.inf)
            populate(bucket['persistent'],full-f0,ps,pf,len(ts))
            populate(bucket['refreshed'],refreshed(d0,D,m,b,k,ts)-f0,rs,rf,len(ts))
            et=Eta[j];beta=alpha*np.exp(-et)+ts[0];ks=alpha+1
            Bs=-ks*np.log1p(avail/beta); Bf=np.log(-np.expm1(Bs)) if avail else -np.inf
            gaps,end=cycle_times(ts,PERIOD,REF);A=gaps.sum()+end;N=len(ts)
            regfull=-rate_nll(et,N,A,alpha)[0];regfirst=-rate_nll(et,1,ts[0],alpha)[0]
            populate(bucket['refractory_rate'],regfull-regfirst,Bs,Bf,N)
        for key,val in bucket.items():by[key][donor]=finish(val)
        seq=np.array(seq);lp=logprob(p,n,xr);S,F=tails(p,1,xr)
        Pr=np.array([np.exp(tails(p,j,xr)[1]) for j in range(1,41)])
        for name in ('raw','intercept','context'):
            theta=np.array([0.] if name=='raw' else fit[name]['theta']);lratio=v['P'][:,:len(theta)]@theta
            normal=np.logaddexp(S,F+lratio);incl=expit(F-S+lratio)
            gain=np.where(n>0,lratio,0.)-normal
            # Divide each positive tail by the same normalizer in log-space.
            factor=np.exp(lratio-normal)
            cal[name][donor]=dict(joint=float(-np.mean(seq+gain)),count=float(-np.mean(lp+gain)),
                first_predicted=float(incl.sum()),first=int((n>0).sum()),
                repeat_predicted=float((Pr[1]*factor).sum()),repeat=int((n>=2).sum()),
                count_predicted=float((Pr.sum(0)*factor).sum()),count_observed=int(n.sum()))
        lpnb,mean,s2,s3=basic_score(v,nbt,float(nbq),n)
        en=v['P']@nbt-np.log(PERIOD)
        lseqnb=-rate_nll(en,n,np.full(n.shape,PERIOD,dtype=float),float(nbq))[0]
        cal['nb'][donor]=dict(joint=float(-np.mean(lseqnb)),count=float(-np.mean(lpnb)),
                first_predicted=float((-np.expm1(-float(nbq)*np.log1p(mean/float(nbq)))).sum()),
                first=int((n>0).sum()),repeat_predicted=float(s2.sum()),repeat=int((n>=2).sum()),
                count_predicted=float(mean.sum()),count_observed=int(n.sum()))
    summary={};difference={};calibration_summary={};calibration_diff={}
    for arm,rr in by.items():
        summary[arm]={};difference[arm]={}
        for key in ('loss','binary','brier','multiplicity','just_one','multi','windows','repeat','predicted'):
            ids=[d for d,v in rr.items() if v and v.get(key) is not None]
            if not ids:continue
            a0=[rr[d][key] for d in ids];b0=[by['persistent'][d][key] for d in ids]
            if key in ('windows','repeat','predicted'):summary[arm][key]=sum(a0)
            else:
                summary[arm][key]=float(np.mean(a0));difference[arm][key]=diff(b0,a0)
        summary[arm]['donors']=sum(v is not None for v in rr.values())
    for name,rr in cal.items():
        calibration_summary[name]={k:(float(np.mean([r[k] for r in rr.values()])) if k in ('count','joint') else sum(r[k] for r in rr.values())) for k in next(iter(rr.values()))}
        calibration_diff[name]={k:diff([rr[d][k] for d in rr],[cal['nb'][d][k] for d in rr]) for k in ('count','joint')}
    out=dict(calibration=fit,after_first=summary,persistent_minus=difference,
        calibrated=calibration_summary,calibrated_minus_nb=calibration_diff,conditional_by_donor=by,calibrated_by_donor=cal)
    z.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
