"""Globally convex proportional-odds survival fits for exact first crossings with donor-level validation."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.special import expit
from path_martingale import PERIOD,TIMES,arrays,chart,combine,diff,family,geom_data,hitlog,logtails,module
from real_counts import newton
from sweep_calibration import LAM

SHAPES=(.5,.75,1.,1.5,2.,3.)


def physical_data(raw,pp,pr,price,gamma,kind):
    dd={d:arrays(v) for d,v in raw.items()};g=combine(dd)
    fin=family(pp) if kind=='bond' else pp;arm=price
    ch=chart(fin,pr,arm,max(2.25,max(g['x'])));out={}
    for d,v in dd.items():
        p=geom_data(v,ch,arm,gamma,'gamma');event=np.array([bool(r[5]) for r in raw[d]['rows']])
        tt=np.array([r[5][0] if r[5] else PERIOD for r in raw[d]['rows']])
        get=lambda t:logtails(p['d'],p['m'],p['beta'],p['k'],t)
        S,F=get(tt);D=hitlog(p['d'],p['m'],p['beta'],p['k'],tt)
        out[d]=dict(P=v['P'],event=event,t=tt,S=S,F=F,logdensity=D,h={s:get(s) for s in TIMES})
    return out


def generic(ref,alpha):
    out={}
    for d,v in ref.items():
        def get(x):
            l=alpha*np.log(np.asarray(x)/PERIOD)
            return -np.logaddexp(0.,l),-np.logaddexp(0.,-l)
        S,F=get(v['t']);D=np.log(alpha)-np.log(v['t'])+S+F
        out[d]=dict(v,S=S,F=F,logdensity=D,h={s:get(s) for s in TIMES})
    return out


def fit(data,duration=False):
    P=np.concatenate([v['P'] for v in data.values()]);y=np.concatenate([v['event'] for v in data.values()]).astype(float)
    F=np.concatenate([v['F'] for v in data.values()]);S=np.concatenate([v['S'] for v in data.values()])
    w=np.concatenate([np.full(len(v['event']),1/len(v['event'])/len(data)) for v in data.values()]);offset=F-S
    trials=1+y;pen=np.r_[0.,np.full(7,LAM)]
    def objective(b):
        u=P@b;z=u+offset;q=expit(z);a=w*trials*q*(1-q)
        return (w@(trials*np.logaddexp(S,F+u)-y*u)+.5*b@(pen*b),
                (w*(trials*q-y))@P+pen*b,P.T@(a[:,None]*P)+np.diag(pen))
    import time
    start=time.perf_counter();b,h=newton(objective,np.zeros(8))
    return dict(theta=b.tolist(),iterations=len(h),gradient_inf=h[-1][1],training_loss_trace=h,
                fit_ms=(time.perf_counter()-start)*1e3)


def score(v,theta):
    u=v['P']@theta;E=v['event'];t=v['t'];A=np.logaddexp(v['S'],v['F']+u)
    l=np.where(E,v['logdensity']+u-2*A,v['S']-A);z={}
    for H,(s,f) in v['h'].items():
        D=np.logaddexp(s,u+f);yes=E&(t<=H)
        z[str(int(H))]=dict(nll=float(-np.where(yes,u+f-D,s-D).mean()),expected=float(np.exp(u+f-D).sum()),observed=int(yes.sum()))
    return dict(joint=float(-l.mean()),windows=len(t),hits=int(E.sum()),h=z)


def main():
    a=argparse.ArgumentParser()
    for s in ('pricing','pde-component','debt','prices','gamma','output'):a.add_argument('--'+s,type=Path,required=True)
    a.add_argument('--data',type=Path,nargs='+',required=True);a.add_argument('--frozen',type=Path);z=a.parse_args();read=lambda p:json.loads(p.read_text())
    raw={}
    for x in z.data:
        d=read(x)
        if set(d)&set(raw):raise ValueError('donor overlap')
        raw.update(d)
    pp=module('martingale_fit_prices',z.pde_component);pr=pp.reference(z.pricing)
    gamma=read(z.gamma)['fits'];D={}
    for name,arm in [('bond',read(z.debt)['arms']['full']),('power',read(z.prices)['1']['arms']['full'])]:
        gp=gamma[name];D[name]=physical_data(raw,pp,pr,arm,gp['starts'][gp['best']],name)
    if z.frozen:fits=read(z.frozen)['fitted']
    else:
        keys=sorted(raw,key=lambda d:hashlib.sha256(('hcsn-sweep-fold:'+d).encode()).hexdigest());fold={d:i%6 for i,d in enumerate(keys)}
        costs={}
        for alpha in SHAPES:
            ref=generic(D['bond'],alpha);c={}
            for j in range(6):
                tr={d:v for d,v in ref.items() if fold[d]!=j};va={d:v for d,v in ref.items() if fold[d]==j}
                t=np.array(fit(tr)['theta']);c.update({d:score(v,t)['joint'] for d,v in va.items()})
            costs[str(alpha)]=dict(heldout=float(np.mean(list(c.values()))),by=c)
        chosen=float(min(costs,key=lambda k:costs[k]['heldout']))
        fits=dict(shape=chosen,cv=costs,heads={k:fit(v) for k,v in D.items()},fold=fold)
        fits['heads']['loglogistic']=fit(generic(D['bond'],chosen))
    D['loglogistic']=generic(D['bond'],fits['shape']);by={};summ={}
    for k,v in D.items():
        b=np.array(fits['heads'][k]['theta']);by[k]={d:score(r,b) for d,r in v.items()};rr=list(by[k].values())
        summ[k]=dict(joint=float(np.mean([x['joint'] for x in rr])),windows=sum(x['windows'] for x in rr),hits=sum(x['hits'] for x in rr),h={})
        for t in rr[0]['h']:
            a=[v['h'][t] for v in rr];summ[k]['h'][t]=dict(nll=float(np.mean([r['nll'] for r in a])),
                expected=sum(r['expected'] for r in a),observed=sum(r['observed'] for r in a))
    gaps={k:diff([x['joint'] for x in by['bond'].values()],[by[k][d]['joint'] for d in by['bond']]) for k in by}
    z.output.write_text(json.dumps(dict(fitted=fits,summary=summ,bond_minus=gaps,by=by),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
