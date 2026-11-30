"""Convex terminal-payoff calibration of a normalized first-hit OR alive-endpoint experiment."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from coarsened_fit import ARMS,H,chart,observation,pointwise
from landmark_fit import law
from two_mode import RIDGE,logmix
from full_price_force import module
from conditional_newton import diff


def raw_components(arm,g,params,single):
    P=g['design6'];ev=g['event'];N=len(ev)
    if arm=='factorized':
        ref=single['factorized'];lam=np.exp(P@np.array(ref['hazard']))
        ls=-H*lam;lf=np.log(-np.expm1(ls))
        ti=lam*g['t']-ev*np.log(lam)
        y=g['y'][~ev];sd=ref['sd']
        d=np.log(y/g['x'][~ev])-P[~ev]@np.array(ref['beta'])
        joint=ti.copy();joint[~ev]+=.5*(np.log(2*np.pi)+(d/sd)**2)+np.log(sd*y)
    else:
        def component(q):
            ls,lf,_,_=law(q[0]*g['dx'],np.full(N,H),g['design']@q[1:])
            return -pointwise(q,g),ls,lf
        if arm=='single':
            logobs,ls,lf=component(np.array(single['full']['param']))
        else:
            rec=params[arm+'_causal'];mo=rec['starts'][rec['best']]
            eta=P@np.array(mo['gate'])
            c1,c2=(component(np.array(q)) for q in mo['q'])
            logobs,ls,lf=[logmix(x,y,eta)[0] for x,y in zip(c1,c2)]
        joint=-logobs;ti=np.where(ev,joint,-ls)
    return dict(P=P,event=ev,ls=ls,lf=lf,joint=joint,time=ti)


def fit(observations,mode):
    P=np.concatenate([r['P'] for r in observations.values()])
    ev=np.concatenate([r['event'] for r in observations.values()]);offset=np.concatenate([r['lf']-r['ls'] for r in observations.values()])
    w=np.concatenate([np.full(len(r['ls']),1/len(observations)/len(r['ls'])) for r in observations.values()])
    if mode=='constant':P=P[:,:1]
    intercept=brentq(lambda x:w@(expit(offset+x)-ev),-float(offset.max())-40.,-float(offset.min())+40.)
    b=np.r_[intercept,np.zeros(P.shape[1]-1)]
    penalty=np.r_[0.,np.full(P.shape[1]-1,RIDGE)]
    def objective(beta):
        z=offset+P@beta;p=expit(z)
        value=w@np.where(ev,np.logaddexp(0.,-z),np.logaddexp(0.,z))+.5*(penalty*beta)@beta
        return value,(w*(p-ev))@P+penalty*beta,P.T@((w*p*(1-p))[:,None]*P)+np.diag(penalty)
    hist=[]
    for i in range(100):
        val,grad,h=objective(b)
        hist.append([float(val),float(abs(grad).max()),float(np.linalg.eigvalsh(h)[0])])
        if abs(grad).max()<5e-10:break
        step=np.linalg.solve(h,grad)
        for j in range(45):
            frac=2.**-j;c=b-frac*step
            if objective(c)[0]<=val-1e-4*frac*(grad@step)+2e-15:break
        else:raise ValueError('offset calibration backtracking failed')
        b=c
    if abs(grad).max()>5e-8:raise ValueError('failed to terminate')
    return dict(beta=b.tolist(),trace=hist,macro_observed=float(w@ev),macro_predicted=float(w@expit(offset+P@b)))


def scores(r,beta):
    eta=r['P'][:,:len(beta)]@beta;ev=r['event'];ls=r['ls'];lf=r['lf']
    log_z=np.logaddexp(ls,lf+eta)
    c=log_z-ev*eta
    joint=r['joint']+c;ti=r['time']+c
    new_s=ls-log_z;new_f=lf+eta-log_z
    if abs(np.logaddexp(new_s,new_f)).max()>1e-10:raise AssertionError('payoff normalization')
    alive=joint[~ev]+new_s[~ev];old_alive=r['joint'][~ev]+ls[~ev]
    hit_time=ti[ev]+new_f[ev]
    if ev.any():assert abs(hit_time-(r['time'][ev]+lf[ev])).max()<1e-9
    assert abs(alive-old_alive).max()<1e-9
    return dict(unified=float(joint.mean()),time=float(ti.mean()),binary=float(np.where(ev,-new_f,-new_s).mean()),
                alive_endpoint=float(alive.mean()),hit_conditional_time=float(hit_time.mean()) if ev.any() else None,
                hits=int(ev.sum()),windows=len(ev),predicted=float(np.exp(new_f).sum()),
                odds_log_min=float(eta.min()),odds_log_max=float(eta.max()))


def main():
    ap=argparse.ArgumentParser()
    for k in ['pricing','pde-component','prices','data','single','modes','output']:
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--frozen',type=Path)
    a=ap.parse_args();obs=json.loads(a.data.read_text());pms=json.loads(a.prices.read_text())['1']['arms']
    single=json.loads(a.single.read_text())['fits'];modes=json.loads(a.modes.read_text())['trained']
    pde=module('calibrated_physical_contract',a.pde_component);pr=pde.reference(a.pricing)
    cap=max(max(max(row[0],row[5]) for row in s['rows']) for s in obs.values());frozen=json.loads(a.frozen.read_text())['fits'] if a.frozen else None
    fitted={};by={};macro={}
    for arm in ['full','drop_E','drop_P','uniform','single','factorized']:
        m=pms.get(arm if arm not in ('single','factorized') else 'full');geom=chart(pde,pr,m,cap) if m else None
        d={k:raw_components(arm,observation(v['rows'],m,geom),modes,single) for k,v in obs.items()}
        for kind in ['constant','features','none']:
            tag=arm+'_'+kind
            f=(frozen[tag] if frozen else fit(d,kind)) if kind!='none' else dict(beta=[0.])
            fitted[tag]=f
            s={k:scores(raw,np.array(f['beta'])) for k,raw in d.items()};by[tag]=s
            ag={k:float(np.mean([rr[k] for rr in s.values()])) for k in ('unified','time','binary','alive_endpoint')}
            ag.update({k:sum(rr[k] for rr in s.values()) for k in ('hits','windows','predicted')});macro[tag]=ag
    full=by['full_features'];gap={}
    for k,base in by.items():
        gap[k]={m:diff([v[m] for v in full.values()],[base[d][m] for d in full]) for m in ('unified','time','binary','alive_endpoint')}
    a.output.write_text(json.dumps(dict(fits=fitted,by_donor=by,summary=macro,gaps=gap),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
