"""Lift a marginal odds head to one all-horizon martingale and compare exact observed first times."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import logsumexp
from post_spike import PERIOD,arrays,chart,combine,diff,family,geom_data,hitlog,logtails,module

TIMES=(5.,10.,20.,40.,60.,80.)


def components(raw,pp,pr,arm,par,theta):
    dd={d:arrays(r) for d,r in raw.items()};g=combine(dd);ch=chart(family(pp),pr,arm,max(2.25,max(g['x'])))
    data={}
    for d,v in dd.items():
        ph=geom_data(v,ch,arm,par,'gamma');ts=[r[5] for r in raw[d]['rows']]
        flag=np.array([bool(y) for y in ts]);t=np.array([y[0] if y else PERIOD for y in ts])
        p=dict(d=ph['d'],m=ph['m'],b=ph['beta'],k=ph['k'],t=t,event=flag,lc=v['P']@theta)
        data[d]=p
    return data


def case(p,delta=0.):
    m=p['m']+delta;k=p['k'];d=p['d'];b=p['b'];t=p['t'];event=p['event']
    s,f=logtails(d,m,b,k,t);sf,ff=logtails(d,m,b,k,PERIOD)
    density=hitlog(d,m,b,k,t)
    return density,s,f,sf,ff


def train(data):
    keys=('d','m','b','t','event','lc');joint={k:np.concatenate([v[k] for v in data.values()]) for k in keys}
    joint['k']=next(iter(data.values()))['k'];w=np.concatenate([np.full(len(v['d']),1/len(data)/len(v['d'])) for v in data.values()])
    def objective(delta):
        m=joint['m']+delta;ev=joint['event'];n=np.empty(len(ev))
        n[ev]=hitlog(joint['d'][ev],m[ev],joint['b'][ev],joint['k'],joint['t'][ev])
        n[~ev]=logtails(joint['d'][~ev],m[~ev],joint['b'][~ev],joint['k'],PERIOD)[0]
        return float(-w@n)
    x=np.linspace(-2,2,81);vals=np.array([objective(v) for v in x])
    candidates=[(v,float(vals[j])) for j,v in enumerate(x) if j==0 or j==len(x)-1]
    for j in range(1,len(x)-1):
        if vals[j]<vals[j-1] and vals[j]<vals[j+1]:
            q=minimize_scalar(objective,bounds=(x[j-1],x[j+1]),method='bounded',options={'xatol':1e-10});candidates.append((q.x,q.fun))
    delta,nll=min(candidates,key=lambda p:p[1])
    return dict(delta=float(delta),training_nll=float(nll),candidates=candidates,boundary=bool(abs(delta)==2.),grid=x.tolist(),nll=vals.tolist())


def score(p,delta):
    k=p['k'];d=p['d'];m=p['m'];b=p['b'];E=p['event'];T=p['t'];A=p['lc']
    lh,s,f,sT,fT=case(p);lh2,s2,f2,sT2,fT2=case(p,delta)
    Zi=np.logaddexp(s,A+f);Zt=np.logaddexp(sT,A+fT)
    named={'physical':np.where(E,lh,sT),'terminal80':np.where(E,lh+A-Zt,sT-Zt),
        'common_odds':np.where(E,lh+A-2*Zi,sT-Zt),'stopped_drift':np.where(E,lh2,sT2)}
    outs={n:dict(joint=float(-l.mean()),windows=len(T),hits=int(E.sum()),density_events=float(-l[E].mean()) if E.any() else None,horizons={}) for n,l in named.items()}
    for t in TIMES:
        st,ft=logtails(d,m,b,k,t);sD,fD=logtails(d,m+delta,b,k,t);yes=E&(T<=t);Z=np.logaddexp(st,A+ft)
        # P(τ>t | 80-ms endpoint tilt) contains terminal nonhits plus future
        # hits between t and 80. Compute F(80)-F(t) on whichever side is stable.
        if t==PERIOD:span=np.full(d.shape,-np.inf)
        else:
            upper=fT<-.69
            span=np.empty(d.shape)
            with np.errstate(divide='ignore'):
                span[upper]=fT[upper]+np.log(-np.expm1(np.minimum(0.,ft[upper]-fT[upper])))
                span[~upper]=st[~upper]+np.log(-np.expm1(np.minimum(0.,sT[~upper]-st[~upper])))
        logits={'physical':(st,ft),'terminal80':(np.logaddexp(sT,A+span)-Zt,A+ft-Zt),
                'common_odds':(st-Z,A+ft-Z),'stopped_drift':(sD,fD)}
        for name,(sn,fn) in logits.items():
            outs[name]['horizons'][str(int(t))]=dict(nll=float(-np.where(yes,fn,sn).mean()),expected=float(np.exp(fn).sum()),observed=int(yes.sum()))
    return outs


def main():
    a=argparse.ArgumentParser()
    for name in ('pricing','pde-component','debt','gamma','heads','output'):a.add_argument('--'+name,type=Path,required=True)
    a.add_argument('--data',type=Path,nargs='+',required=True);a.add_argument('--frozen',type=Path);z=a.parse_args();read=lambda p:json.loads(p.read_text())
    raw={}
    for x in z.data:
        v=read(x)
        if set(raw)&set(v):raise ValueError('donor overlap')
        raw.update(v)
    pp=module('martingale_price',z.pde_component);pr=pp.reference(z.pricing);arm=read(z.debt)['arms']['full']
    gamma=read(z.gamma)['fits']['bond'];par=gamma['starts'][gamma['best']]
    theta=np.array(read(z.heads)['fitted']['heads']['physical']['theta'])
    parts=components(raw,pp,pr,arm,par,theta);fit=read(z.frozen)['fitted'] if z.frozen else train(parts)
    by={d:score(p,fit['delta']) for d,p in parts.items()};summary={};diffs={}
    for name in next(iter(by.values())):
        lst=[v[name] for v in by.values()]
        summary[name]=dict(joint=float(np.mean([v['joint'] for v in lst])),windows=sum(v['windows'] for v in lst),hits=sum(v['hits'] for v in lst),horizons={})
        for t in lst[0]['horizons']:
            R=[v['horizons'][t] for v in lst];summary[name]['horizons'][t]=dict(nll=float(np.mean([r['nll'] for r in R])),
                    expected=sum(r['expected'] for r in R),observed=sum(r['observed'] for r in R))
        diffs[name]=diff([v['common_odds']['joint'] for v in by.values()],[v[name]['joint'] for v in by.values()])
    z.output.write_text(json.dumps(dict(fitted=fit,summary=summary,common_minus=diffs,by=by),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
