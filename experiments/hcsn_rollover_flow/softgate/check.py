"""Directional gradients, implicit threshold, scale symmetry and real packet checks."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sparse.packet import BUDGETS,D
from sparse.channel import predict,settings,transmit
from sparse.check import close,group
from .relax import gate,run,dynamics,terms,GAIN
from .study import HERE,MODES,NONLINEAR,PAIRS


def test_math():
    rng=np.random.default_rng(3618)
    g=rng.normal(0,.05,(5,D))
    u=rng.normal(size=g.shape)
    v=rng.normal(size=g.shape)
    def score(x):
        return (gate(x,3)[0]*u).sum()
    a,r,den,err=gate(g,3)
    analytic=r*(u-(u*r).sum(1,keepdims=True)/den)
    close(np.sum(analytic*v),(score(g+1e-6*v)-score(g-1e-6*v))/(2e-6),2e-6)
    assert (a.sum(1)<3).all()
    rows=[]
    X=rng.normal(0,.15,(6,5,D))
    omega=np.exp(rng.normal(0,.3,D))
    par=rng.normal(0,.12,(3,D))
    w=rng.uniform(.16,.30,D)
    for m in MODES:
        if m!='dpcm':
            q=par[2]
            s=rng.normal(0,.2,(3,D))
            h=rng.normal(0,.2,(3,D))
            r0=terms(np.zeros_like(s),m,GAIN)[1]
            pn,hn,_=dynamics(s,h,q,m,r0)
            p,h1=predict(np.exp(q)*s,r0+np.exp(q)*h,m)
            close(pn*np.exp(q),p)
            close(r0+hn*np.exp(q),h1)
        for b in BUDGETS:
            def score(x,g=False):
                return run(X,m,x,w,b,omega,grad=g)
            value,grad,activity,e=score(par,True)
            directions=rng.normal(size=(4,3,D))
            for j in range(3):
                directions[j,(j+1)%3]=0.
                directions[j,(j+2)%3]=0.
            worst=0.
            for delta in directions:
                direct=np.sum(grad*delta)
                approx=(score(par+1e-6*delta)[0]-score(par-1e-6*delta)[0])/(2e-6)
                worst=max(worst,abs(direct-approx))
                close(direct,approx,2e-7)
            if m not in NONLINEAR:
                assert np.all(grad[2]==0.)
            rows.append(dict(mode=m,limit=b[0],objective=value,norm_q=np.linalg.norm(grad[2]),
                             activity=activity,max_abs=worst,budget_error=e))
    print('max directional error',max(r['max_abs']for r in rows))
    return rows


def packet_scales(x):
    rng=np.random.default_rng(6015)
    q=rng.uniform(-.45,.45,size=D)
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    rows=[]
    for m in MODES:
        for budget in BUDGETS:
            w=settings(x,m,budget[1],k)
            a,mask,*_=transmit(x,m,k,w,budget,np.ones(D))
            b,other,*_=transmit(x,m,k*np.exp(q),w*np.exp(q),budget,np.exp(-2*q))
            if m not in NONLINEAR:
                # Exact ties in byte inputs can change order after machine rounding.
                # Repeat using dequantization noise to test the no-tie theorem.
                cont=x.copy()
                cont[:,1:]+=rng.uniform(-.05,.05,size=cont[:,1:].shape)
                c,maskc,*_=transmit(cont,m,k,w,budget,np.ones(D))
                d,maskd,*_=transmit(cont,m,k*np.exp(q),w*np.exp(q),budget,np.exp(-2*q))
                assert np.array_equal(maskc,maskd)
                close(c,d)
            rows.append(dict(mode=m,limit=budget[0],mask_diff=np.mean(mask!=other),
                             rms=np.sqrt(np.mean((a-b)**2))))
    return rows


def check(root,inputs,update):
    from .harden import bound_test,FACTORS
    bound_test()
    temps=read(root/'temperature.csv')
    assert len(temps)==len(MODES)*len(BUDGETS)*len(FACTORS)
    assert all(float(r['residual'])<1.e-7 and float(r['mean'])>=0. for r in temps)
    gradients=test_math()
    if update:
        save(root/'gradient.csv',gradients)
    for t,r in zip(gradients,read(root/'gradient.csv'),strict=True):
        close(t['norm_q'],float(r['norm_q']))
        assert float(r['max_abs'])<2.e-7
    if inputs:
        x,y,who=data(inputs)
        rows=packet_scales(x[:PREFIX])
        if update:
            save(root/'symmetry.csv',rows)
        for t,r in zip(rows,read(root/'symmetry.csv'),strict=True):
            close(t['mask_diff'],float(r['mask_diff']),.001)
    models=group(root,'',PAIRS,32)
    other=read(HERE.parent/'sparse'/'summary.csv')
    for r in other:
        key=r['model'].replace('/plain/','/initial/')
        if key in models:
            close(models[key].mean(0),[float(r[k])for k in ('accuracy','risk','bits')])
    for r in read(root/'distortion.csv'):
        assert float(r['gate_residual'])<1.e-7 and float(r['packet_residual'])<1.e-10
        close(int(r['correct']),models[r['model']][:,0].sum()*20)
    for r in read(root/'lock.csv'):
        if r['mode']not in NONLINEAR or r['arm']=='fixed':
            assert all(float(r[f'scale{i:02}'])==0. for i in range(D))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--inputs',type=Path)
    p.add_argument('--write-checks',action='store_true')
    args=p.parse_args()
    check(args.output,args.inputs,args.write_checks)
