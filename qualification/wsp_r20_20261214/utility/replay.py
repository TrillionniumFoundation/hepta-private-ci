"""Evaluate the written finite policy on held histories with and without feedback."""
from itertools import product
import json
import sys

import numpy as np

import law

SC=list(product(range(3),[0.,.1,.25,.5]))
def score(acts,y,lag,fee):
    cash=np.where(acts,acts*y[:,lag,0]-y[:,lag,1]-fee,0.)
    assert np.all(abs(acts).reshape(-1,4).sum(1)<=2)
    lower=upper=hour=total=0.
    for j,r in reversed(list(enumerate(cash))):
        if j%4==3: hour=0.
        if np.isfinite(r):
            lower=max(-4.,min(4.,r+law.G*lower))
            upper=max(-4.,min(4.,r+law.G*upper))
            hour=max(-4.,min(4.,r+law.G*hour))
        else: lower,hour,upper=-4.,-4.,4.
        if j%4==0: total+=hour
    return [np.nansum(cash),lower,upper,total,np.isnan(cash).sum(),(acts>0).sum(),(acts<0).sum()]

def aggregate(day):
    total=day.sum(0)
    nominal=total[5]
    good=(total[:,4]==0)&(total[:,0]>0)&(total[:,1]>0)
    omit=total[None,:,:]-day
    survives=(omit[:,:,4]==0)&(omit[:,:,0]>0)&(omit[:,:,1]>0)
    return dict(nominal=nominal.tolist(),minima=total.min(0)[:4].tolist(),
            max_gaps=int(total[:,4].max()),passes=int(good.sum()),delete_one_pass=int(survives.all(0).sum()),
            delete_min=omit.min((0,1))[:2].tolist(),active_days=int(np.count_nonzero(day[:,5,5:].sum(1))))

def trial(d,mode,pr,feature='joint',baseline=None):
    rec={}
    acts={}
    feedback=0
    for k in 'YWXZ':
        p=law.panel(d,k,feature)
        dates=p.t//law.DAY
        days=np.unique(dates)
        ids=[np.flatnonzero(dates==day) for day in days]
        assert len(days)==9
        x=np.array([[law.decide(p,ii,pr,mode,lag,fee) for lag,fee in SC] for ii in ids])
        feedback+=int(np.sum(x!=x[:,5:6]))
        acts[k]=x
        for kind,c in [('closed',x),('frozen',np.broadcast_to(x[:,5:6],x.shape))]:
            z=np.array([[score(a,p.y[ii],l,f) for a,(l,f) in zip(C,SC)] for ii,C in zip(ids,c)])
            if k=='Y' and kind=='closed': rec['Y_daily_nominal']=z[:,5].tolist()
            for grp,sel in [('B',slice(0,3)),('C',slice(3,6)),('F',slice(6,9)),('all',slice(None))]:
                name=k+'_'+grp
                a=aggregate(z[sel])
                if kind=='closed':
                    rec[name]=a
                    if baseline is not None:
                        a['nominal_changed_slots']=int(np.sum(c[sel,5]!=baseline[k][sel,5]))
                elif not np.array_equal(c[sel],x[sel]):
                    rec[name]['frozen']=a
    rec['feedback_changes']=feedback
    return rec,acts

def describe(pr):
    root=pr.n*(pr.n+1)//2
    L=pr.L[0,:,2,root]
    U=pr.U[0,:,2,root]
    return dict(intervals=np.stack([L,U],1).tolist(),max_width=float((U-L).max()),
              slots=pr.W.size,bytes=pr.bytes,origin=pr.blank,program=pr.sha)

def experiment(d):
    solve=law.compile_solver()
    out={}
    compare=None
    for feature,n in [('joint',32),('joint',8),('joint',16),('joint',64),
                      *((m,32) for m in ['no_path','no_first','no_reset','no_belief','constant','price','rotate','complete'])]:
        events,counts=law.empirical(d,feature)
        pr=law.program(solve,events,n)
        name=feature+'_'+str(n)
        rec,x=trial(d,feature,pr,feature,compare)
        out[name]=dict(fit=counts,bounds=describe(pr),replay=rec)
        if compare is None:
            compare=x
            for mode in ['hour','forget','v8','wait']:
                y,_=trial(d,mode,pr if mode in ['hour','forget'] else None,baseline=x)
                out[mode]=dict(replay=y)
        print(name,rec['Y_all']['nominal'],rec['Y_F']['passes'],flush=True,file=sys.stderr)
    return out

if __name__=='__main__':
    if not __debug__: raise SystemExit('need assertions')
    d=law.load(sys.argv[1])
    print(json.dumps(experiment(d),allow_nan=False,separators=(',',':')))
