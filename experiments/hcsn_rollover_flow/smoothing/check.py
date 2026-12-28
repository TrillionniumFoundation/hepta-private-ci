"""Offline audit of thermal sensitivity, certificates, paired controls and DPCM ties."""
from pathlib import Path
import argparse
import numpy as np
from joint.check import read
from sparse.check import close,group
from sparse.packet import D,BUDGETS
from sparse.channel import settings
from flow.kernel import DT,EPS,terms
from softgate.relax import GAIN
from . import study,reference
from .certificate import certified,lipschitz,verify
from .tangent import tangent,verify as verify_differential


def offline(root):
    main=group(root,'',study.PAIRS,72)
    ctrl=group(root,'control_',reference.PAIRS,25)
    for k,values in ctrl.items():
        if k!='raw' and '/integer/'not in k:
            close(values,main[k+'/reference'])
    for r in read(root/'decisions.csv'):
        close(int(r['correct']),ctrl[r['model']][:,0].sum()*20)
        close(int(r['correct'])-int(r['fixed'])+int(r['lost']),ctrl['raw'][:,0].sum()*20)
        assert int(r['changed'])>=int(r['fixed'])+int(r['lost'])
    cert=read(root/'certificate.csv')
    assert len(cert)==72
    for r in cert:
        assert 0<=int(r['step11'])<=int(r['step6'])<=int(r['step1'])<=540
        assert int(r['observed'])>=int(r['step11'])
    tr=read(root/'trajectory.csv')
    assert len(tr)==384 and all(float(r['arithmetic'])>=0. for r in tr)
    assert len(read(root/'parameters.csv'))==72
    for r in read(root/'differential.csv'):
        assert float(r['check'])<2.e-6
        assert float(r['peak'])>=float(r['p95'])>=float(r['median'])
    for r in read(root/'integer.csv'):
        assert int(r['first_at_tie'])==int(r['same_address'])==int(r['train_changed'])+int(r['test_changed'])
        if r['arm']=='reference':
            size=48 if r['limit']=='3'else 75
            key=f"{size}/integer/{r['temp']}"
            close(float(r['risk']),ctrl[key][:,1].mean())
            close(int(r['correct']),ctrl[key][:,0].sum()*20)
    for r in read(root/'effects.csv'):
        close(float(r['correct']),main[r['model']][:,0].sum()*20)


def synthetic():
    # A numerical grid is an independent cross-check of the analytic segment bound.
    s=np.linspace(-8.099,7.899,32001)
    K,r,Kx,rx=terms(s,'hx',GAIN)
    A,B,_=lipschitz('hx')
    assert np.max(abs(1-DT*(K+s*Kx+rx)))<=A
    assert np.max(abs(DT*EPS*rx))<=B
    rng=np.random.default_rng(717)
    x=rng.integers(76,177,size=(32,12,D)).astype(float)
    k=np.full(D,.003)
    X=k*(x[:,1:]-x[:,:1])
    for m in study.MODES:
        for b in BUDGETS:
            w=settings(x,m,b[1],k)
            par=rng.uniform(-.2,.2,(3,D))
            J=tangent(X,m,b,w,par,'gate')
            verify_differential(X,m,b,w,par,'gate',J)
            for radius in (1.e-8,1.e-5):
                good,mask,digits,_=certified(x,m,b,k,w,par,radius)
                for _ in range(5):
                    alt=par+radius*rng.choice([-1.,1.],size=par.shape)
                    verify(x,k,w,m,b,alt,mask,digits,good)
    print('Verified polynomial bounds, tangents and synthetic box corners.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=study.HERE)
    args=p.parse_args()
    offline(args.output)
    synthetic()
