"""Check fixed-event sensitivities, post-write monotonicity, paired statistics and timing."""
import argparse
from pathlib import Path
import numpy as np
from joint.check import read
from joint.frame import data,PREFIX
from sparse.packet import BUDGETS,D
from sparse.check import close,group
from sparse.channel import settings
from softgate.study import MODES,HERE as SOFT
from .study import HERE,PAIRS
from .write import LINEAR,capture,replay,move,solve


def derivative_audit():
    rng=np.random.default_rng(8717)
    raw=rng.integers(86,156,size=(25,12,D)).astype(float)
    k=np.full(D,.006)
    X=(raw[:,1:]-raw[:,:1])*k
    worst=0.
    for b in BUDGETS:
        for m in MODES:
            base=settings(raw,m,b[1],k)
            par=rng.uniform(-.1,.1,(3,D))
            mask,code,pred=capture(raw,k,m,base,b,par)
            z,J=replay(m,base,b,par,mask,code,True)
            close(z,pred)
            v=rng.uniform(-.1,.1,(2,D))
            def fixed(scale):
                return replay(m,base,b,move(par,v,scale),mask,code)
            analytic=(J*v.T).sum(-1)
            approx=(fixed(1e-5)-fixed(-1e-5))/(2e-5)
            worst=max(worst,np.max(abs(analytic-approx)))
            close(analytic,approx,5.e-8)
            if m in LINEAR:
                step=solve(m,par,J,X-z)
                full=move(par,step,1.)
                best=replay(m,base,b,full,mask,code)
                err=np.sum((best-X)**2,axis=(0,1))
                close(best,z+(J*step.T).sum(-1))
                for t in np.linspace(-.5,.5,101):
                    cand=z*np.exp(t-par[1])
                    assert np.all(err<=np.sum((cand-X)**2,axis=(0,1))+1.e-10)
    print('maximum directional error',worst)


def check(root,bp):
    derivative_audit()
    models=group(root,'',PAIRS,36)
    for r in read(bp/'summary.csv'):
        key=r['model'].replace('/full/','/bp/')
        if key in models:
            close(models[key].mean(0),[float(r[z])for z in ('accuracy','risk','bits')])
    dist=read(root/'distortion.csv')
    rows=read(root/'updates.csv')
    assert len(dist)==36 and len(read(root/'lock.csv'))==12
    for r in dist:
        assert float(r['packet_residual'])<1.e-10
        close(models[r['model']][:,0].sum()*20,float(r['correct']))
    for model in MODES:
        for limit in (3,5):
            log=[r for r in rows if r['mode']==model and int(r['limit'])==limit]
            assert 0<len(log)<=6
            for j,r in enumerate(log):
                assert int(r['iteration'])==j+1
                assert float(r['after'])<=float(r['before'])
                if j:
                    close(float(r['before']),float(log[j-1]['after']))
                if model in LINEAR:
                    close(float(r['frozen']),float(r['linearized']))
                if float(r['accepted'])==0.:
                    assert j==len(log)-1
                    close(float(r['after']),float(r['before']))
    from .schedule import PAIRS as SHORT
    shorter=group(root,'schedule_',SHORT,14)
    for n in (48,75):
        close(shorter[f'{n}/write'],models[f'{n}/write/hx'])
    schedule=read(root/'schedule.csv')
    assert len(schedule)==42
    for r in schedule:
        close(float(r['total']),sum(float(r[k])for k in ('prepare','fit','packet_readout')))
    arithmetic=read(root/'arithmetic.csv')
    assert len(arithmetic)==192
    for r in read(root/'arithmetic_summary.csv'):
        if r['arithmetic']=='square_first':
            block=models[r['bytes']+'/bp/hx']
            close(float(r['risk']),block[:,1].mean())
            close(int(r['correct']),block[:,0].sum()*20)
    timing=read(root/'timing.csv')
    assert len(timing)==12
    for r in timing:
        close(float(r['total']),sum(float(r[k])for k in ('prepare','fit','packet_readout')))
    for size in (48,75):
        for mode in ('write','bp'):
            t=[r for r in timing if int(r['bytes'])==size and r['method']==mode]
            assert len(t)==3
            print(size,mode,{k:round(float(np.median([float(r[k])for r in t])),4)
                        for k in ('prepare','fit_first','fit','packet_readout','total')})


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    check(args.output,args.bp)
