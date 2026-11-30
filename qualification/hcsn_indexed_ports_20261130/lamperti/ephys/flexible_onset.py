"""Matched nonproportional piecewise exponential hazard, including earlier-sweep-only adaptation."""
import argparse
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.special import logsumexp
from real_counts import arrays,diff,newton
from post_spike import tilt_fit
from martingale_fit import fit as odds_fit
from sweep_calibration import LAM,PRIOR,WIDTHS
from path_martingale import TIMES

EDGES=np.array([0.,2.5,5.,10.,20.,35.,50.,65.,80.])
J=len(EDGES)-1
STYLES=('shared','linear','full')
SMOOTHS=(.001,.01,.1,1.)
GLOBAL={}


def design(name):
    dim={'shared':15,'linear':22,'full':64}[name]
    T=np.zeros((J,8,dim));time=(EDGES[:-1]+EDGES[1:])/2;time=(time-time.mean())/time.std()
    for j in range(J):
        T[j,0,j]=1.
        for k in range(7):
            if name=='full':T[j,k+1,J+j*7+k]=1.
            else:
                T[j,k+1,J+k]=1.
                if name=='linear':T[j,k+1,J+7+k]=time[j]
    return T


def arrays0(raw,official=False):
    dd={}
    for d,r in raw.items():
        v=arrays(r);events=[t[6 if official else 5] for t in r['rows']]
        ev=np.array([len(q)>0 for q in events]);t=np.array([ts[0] if ts else 80. for ts in events])
        if np.any((t<=0)|(t>80+1e-7)):raise ValueError('invalid first-event time')
        t=np.minimum(t,80.);idx=np.clip(np.searchsorted(EDGES,t,side='left')-1,0,J-1)
        hit=np.zeros((len(t),J));hit[np.flatnonzero(ev),idx[ev]]=1.
        ex=np.clip(t[:,None]-EDGES[:-1],0,np.diff(EDGES));sw=np.array([q[7] for q in r['rows']])
        dd[d]=dict(P=v['P'],event=ev,t=t,hit=hit,expo=ex,bin=idx,sweep=sw)
    return dd


def hazard_fit(dd,name,smooth):
    T=design(name);P=np.concatenate([v['P'] for v in dd.values()]);h=np.concatenate([v['hit'] for v in dd.values()])
    E=np.concatenate([v['expo'] for v in dd.values()]);w=np.concatenate([np.full(len(v['t']),1/len(dd)/len(v['t'])) for v in dd.values()])
    hit=w[:,None]*h;expo=w[:,None]*E
    slope=T[:,1:,:].reshape(-1,T.shape[2]);td=np.diff(T,axis=0).reshape(-1,T.shape[2])
    pen=(LAM/J)*slope.T@slope+(smooth/(J-1))*td.T@td
    init=np.zeros(T.shape[2]);init[:J]=np.log(hit.sum()/expo.sum())
    def objective(b):
        eta=P@np.einsum('jpd,d->pj',T,b)
        with np.errstate(over='raise'):mu=expo*np.exp(eta)
        loss=mu.sum()-np.sum(hit*eta)+.5*b@pen@b
        g=np.einsum('jpd,pj->d',T,P.T@(mu-hit))+pen@b;H=pen.copy()
        for j in range(J):H+=T[j].T@(P.T@(mu[:,j,None]*P))@T[j]
        return loss,g,H
    return newton(objective,init)


def intervals_data(dd,name,b):
    B=np.einsum('jpd,d->pj',design(name),b);out={}
    for d,v in dd.items():
        eta=v['P']@B;rates=np.exp(eta);st=-np.sum(v['expo']*rates,axis=1)
        f=np.log(-np.expm1(st));density=eta[np.arange(len(st)),v['bin']]+st
        horizons={}
        for H in TIMES:
            ex=np.clip(H-EDGES[:-1],0,np.diff(EDGES));s=-(rates@ex)
            horizons[H]=(s,np.log(-np.expm1(s)))
        out[d]=dict(v,S=st,F=f,logdensity=density,h=horizons)
    return out


def fullscore(v,theta):
    u=v['P']@theta;z=np.logaddexp(v['S'],v['F']+u)
    l=np.where(v['event'],v['logdensity']+u-2*z,v['S']-z)
    return float(-l.mean())


def onset_fit(dd):
    P=np.concatenate([v['P'] for v in dd.values()]);y=np.concatenate([v['event'] for v in dd.values()])
    A=np.concatenate([v['h'][80.][1]-v['h'][80.][0] for v in dd.values()])
    w=np.concatenate([np.full(len(v['t']),1/len(dd)/len(v['t'])) for v in dd.values()])
    return tilt_fit(P,y,A,w,LAM)[0]


def first_score(v,t,width,style):
    S,F=v['h'][80.];u=F-S+v['P']@t;A=(width if style!='cold' else 0.)*np.array([-1.,0.,1.]);lo=u[:,None]+A
    q=-np.logaddexp(0.,-lo);s=-np.logaddexp(0.,lo);w=PRIOR.copy();yy=v['event'];out=np.empty(len(u));prob=np.empty(len(u));joint=0.
    for sw in np.unique(v['sweep']):
        take=v['sweep']==sw;p=np.where(yy[take,None],q[take],s[take])
        prob[take]=np.exp(logsumexp(w+q[take],axis=1));out[take]=logsumexp(w+p,axis=1)
        logblock=p.sum(0);norm=logsumexp(w+logblock);joint+=norm
        if style=='adaptive':w+=logblock-norm
    return dict(binary=float(-out.mean()),expected=float(prob.sum()),observed=int(yy.sum()),brier=float(np.mean((prob-yy)**2)),sweep_joint_binary_per_window=float(-joint/len(u)))


def candidate(arg):
    name,sm=arg;dd=GLOBAL['data'];fold=GLOBAL['fold'];out={}
    for j in range(6):
        tr={d:v for d,v in dd.items() if fold[d]!=j};va={d:v for d,v in dd.items() if fold[d]==j}
        b,h=hazard_fit(tr,name,sm);mod=intervals_data(va,name,b)
        out[str(j)]=dict(theta=b.tolist(),score={d:fullscore(v,np.zeros(8)) for d,v in mod.items()},iterations=len(h))
    vals=[q for row in out.values() for q in row['score'].values()]
    return name+'_'+str(sm),dict(name=name,smooth=sm,cv=float(np.mean(vals)),folds=out)


def train(dd,fold,workers):
    GLOBAL.update(data=dd,fold=fold)
    choices=[(n,s) for n in STYLES for s in SMOOTHS]
    if workers>1:
        import multiprocessing as mp
        with ProcessPoolExecutor(workers,mp_context=mp.get_context('fork')) as ex:allc=dict(ex.map(candidate,choices))
    else:allc=dict(map(candidate,choices))
    key=min(allc,key=lambda name:allc[name]['cv']);best=allc[key];name=best['name'];sm=best['smooth']
    timecv={k:{} for k in ('raw','odds')};widthcv={str(s):{} for s in WIDTHS}
    for j in range(6):
        b=np.array(best['folds'][str(j)]['theta']);m=intervals_data(dd,name,b);tr={d:v for d,v in m.items() if fold[d]!=j};va={d:v for d,v in m.items() if fold[d]==j}
        ht=np.array(odds_fit(tr)['theta']);ho=onset_fit(tr)
        for d,v in va.items():
            timecv['raw'][d]=fullscore(v,np.zeros(8));timecv['odds'][d]=fullscore(v,ht)
            for s in WIDTHS:widthcv[str(s)][d]=first_score(v,ho,s,'adaptive')['binary']
    avg=lambda v:float(np.mean(list(v.values())));tbest=min(timecv,key=lambda n:avg(timecv[n]));sbest=min(widthcv,key=lambda n:avg(widthcv[n]))
    b,trace=hazard_fit(dd,name,sm);base=intervals_data(dd,name,b);ht=odds_fit(base);ho=onset_fit(base)
    return dict(selected=key,arch=name,smooth=sm,theta=b.tolist(),iterations=len(trace),grid={k:v['cv'] for k,v in allc.items()},
                time_selected=tbest,theta_time=ht['theta'],time_cv={k:avg(v) for k,v in timecv.items()},width=float(sbest),
                width_cv={k:avg(v) for k,v in widthcv.items()},theta_detection=ho.tolist(),fold=fold)


def main():
    a=argparse.ArgumentParser();a.add_argument('--data',type=Path,nargs='+',required=True);a.add_argument('--folds',type=Path,required=True)
    a.add_argument('--official',action='store_true');a.add_argument('--frozen',type=Path);a.add_argument('--output',type=Path,required=True);a.add_argument('--workers',type=int,default=1)
    z=a.parse_args();read=lambda p:json.loads(p.read_text());raw={}
    for src in z.data:
        x=read(src)
        if set(x)&set(raw):raise ValueError('donor overlap')
        raw.update(x)
    dd=arrays0(raw,z.official);fold=read(z.folds)['fitted']['fold']
    if not z.frozen and set(raw)!=set(fold):raise ValueError('training donors differ')
    fit=read(z.frozen)['fitted'] if z.frozen else train(dd,fold,z.workers)
    bas=intervals_data(dd,fit['arch'],np.array(fit['theta']));time=np.array(fit['theta_time']);on=np.array(fit['theta_detection'])
    by={}
    for d,v in bas.items():
        b={style:first_score(v,on,fit['width'],style) for style in ('cold','prior','adaptive')}
        b['exact_time']=fullscore(v,time if fit['time_selected']=='odds' else np.zeros(8));b['time_raw']=fullscore(v,np.zeros(8));b['time_odds']=fullscore(v,time)
        by[d]=b
    summ={}
    for style in ('cold','prior','adaptive'):
        summ[style]={k:(sum(r[style][k] for r in by.values()) if k in ('observed','expected') else float(np.mean([r[style][k] for r in by.values()]))) for k in next(iter(by.values()))[style]}
    for k in ('exact_time','time_raw','time_odds'):summ[k]=float(np.mean([v[k] for v in by.values()]))
    z.output.write_text(json.dumps(dict(fitted=fit,summary=summ,by=by),separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':main()
