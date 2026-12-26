"""Rebuild paired statistics, verify hard packets and exact finite-tree gradients."""
from pathlib import Path
import argparse
import itertools
import numpy as np
from joint.check import read
from joint.inference import comparisons
from joint.frame import data,PREFIX
from . import evaluate,train,recovery
from .packet import T,D,BUDGETS,capacity,pack,unpack
from .channel import DT,init,predict,quantize,restore,transmit,select,settings


def close(x,y,atol=1e-10):
    np.testing.assert_allclose(x,y,rtol=0.,atol=atol)


def packet_test():
    rng=np.random.default_rng(1358)
    for budget in BUDGETS:
        limit,bits,width=budget
        start,n=capacity(limit,bits)
        assert n<=(1<<width)
        # Round-trip every address subset. Use all-max, all-zero and random values.
        order=[a for j in range(limit+1)for a in itertools.combinations(range(D),j)]
        batch=(len(order)+T-1)//T
        f=rng.integers(0,256,size=(batch,D),dtype='u1')
        m=np.zeros((batch,T,D),bool)
        for i,a in enumerate(order):
            m[i//T,i%T,list(a)]=True
        assert sum(m.sum(2).ravel()==limit)>0
        for q in (np.zeros_like(m,dtype='u1'),np.full(m.shape,(1<<bits)-1,'u1'),
                  rng.integers(0,1<<bits,m.shape,dtype='u1')):
            buf=pack(f,m,q,budget)
            f2,m2,v=unpack(buf,budget)
            assert np.array_equal(f2,f) and np.array_equal(m2,m) and np.array_equal(q[m],v[m])
        bad=buf.copy()
        bad[0,D:D+width//8]=255
        if width%8:
            bad[0,D+width//8]=255
        try:
            unpack(bad,budget)
        except ValueError:
            pass
        else:
            raise AssertionError('Invalid word accepted')
        if width*T%8:
            bad=buf.copy()
            bad[0,-1]|=1
            try:
                unpack(bad,budget)
            except ValueError:
                pass
            else:
                raise AssertionError('Nonzero padding accepted')
        print('verified',len(order),'address sets,',n,'feasible words')
    # Exhaustive maximum on small arrays with exact ties and harmful actions.
    gain=rng.integers(-5,5,size=(20,7))
    for k in range(1,6):
        got=(select(gain,k)*gain).sum(1)
        best=np.max([gain[:,z].sum(1)for i in range(k+1)
                     for z in itertools.combinations(range(7),i)],axis=0)
        close(got,best)


def exact(theta,mode):
    """Enumerate all orders on a two-step, three-channel recurrent system."""
    cells=np.array([[.25,-.32,.15],[-.16,.22,-.255]])
    depth=2
    w=np.array([.25,.22,.27])
    a=np.array([1.,2.,.4])
    prob=0.;loss=0.;grad=np.zeros(3)

    def step(t,x,s,h,prefix,g):
        nonlocal prob,loss,grad
        if t==len(cells):
            value=np.sum(a*(cells[-1]-x)**2)
            prob+=prefix
            loss+=value*prefix
            grad+=value*prefix*g
            return
        p,hnew=predict(s,h,mode)
        u=cells[t]-x
        z=p+DT*u
        d=restore(quantize(z,w,3),w,3)
        gain=u*u-((d-z)/DT)**2
        def visit(mask,pr,score):
            q=train.probabilities(np.where(mask,0.,gain)[None],theta)[0]
            if mask.sum()==depth or q.sum()==0.:
                nxt=np.where(mask,d,p)
                step(t+1,x+(nxt-p)/DT,nxt,hnew,pr,score)
            else:
                for i in np.flatnonzero(q):
                    new=mask.copy()
                    new[i]=True
                    visit(new,pr*q[i],score+np.eye(3)[i]-q)
        visit(np.zeros(3,bool),prefix,g)
    x=np.zeros(3)
    step(0,x,*init(x,mode),1.,np.zeros(3))
    close(prob,1.)
    return loss,grad


def gradient():
    theta=np.array([.37,-.1,.25])
    for mode in evaluate.CORE:
        loss,g=exact(theta,mode)
        diff=np.array([(exact(theta+v,mode)[0]-exact(theta-v,mode)[0])/(2e-5)
                        for v in np.eye(3)*1e-5])
        assert np.linalg.norm(g)>.0001
        close(diff,g)
        print('gradient',mode,'residual',np.max(abs(diff-g)))


def group(root,prefix,pairs,total):
    records=read(root/(prefix+'actors.csv'))
    summary=read(root/(prefix+'summary.csv'))
    assert len(records)==total*27 and len(summary)==total
    bank={}
    for r in records:
        keys=['accuracy','risk']+(['bits'] if 'bits' in r else [])
        a=bank.setdefault(r['model'],np.full((27,len(keys)),np.nan))
        i=int(r['actor'])
        assert 0<=i<27 and np.isnan(a[i]).all()
        a[i]=[float(r[k])for k in keys]
    for r in summary:
        z=bank[r['model']]
        assert np.isfinite(z).all() and (z[:,0]>=0).all() and (z[:,0]<=1).all()
        close(z.mean(0),[float(r[k])for k in keys])
        if prefix=='random_':
            close(float(r['risk']),float(r['bias_sq'])+float(r['variance']))
    for expected,row in zip(comparisons('all',bank,pairs),read(root/(prefix+'paired.csv')),strict=True):
        for k,v in expected.items():
            if isinstance(v,str):
                assert v==row[k]
            else:
                close(v,float(row[k]))
    print('verified',prefix,total,'models')
    return bank


def check(root,inputs):
    packet_test()
    gradient()
    main=group(root,'',evaluate.PAIRS,42)
    group(root,'threshold_',evaluate.THRESHOLDS,14)
    rec=group(root,'recover_',recovery.PAIRS,24)
    trained=group(root,'train_',train.PAIRS,12)
    group(root,'random_',train.PAIRS,12)
    for alt in (trained,rec):
        for name in set(main)&set(alt):
            close(main[name],alt[name])
    for row in read(root/'activity.csv'):
        assert int(row['bytes']) in (48,75) and float(row['check'])<1e-10
        assert float(row['max_events'])<=int(row['limit'])
        if '/cross/' in row['model']:
            close(float(row['audio_events']),0.)
    for r in read(root/'initial.csv'):
        if r['split']=='holdout' and int(r['channel'])<10:
            assert float(r['minimum'])>-.10
    if inputs:
        x,_,_=data(inputs)
        k=.16/np.maximum(np.diff(x[:PREFIX],axis=1).std((0,1)),1.)
        a=x[PREFIX:PREFIX+64]
        b=a.copy()
        b[:,7:]=a[:,7:][:,::-1]
        for m in evaluate.MODES:
            for budget in BUDGETS:
                w=settings(x[:PREFIX],m,budget[1],k)
                z,mask,*_=transmit(a,m,k,w,budget,1.)
                z2,mask2,*_=transmit(b,m,k,w,budget,1.)
                assert np.array_equal(mask[:,:6],mask2[:,:6])
                close(z[:,:7],z2[:,:7])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--output',type=Path,default=evaluate.HERE)
    p.add_argument('--inputs',type=Path)
    args=p.parse_args()
    check(args.output,args.inputs)
