"""Exact rank-one update of all gate scores on a fixed dictionary. Small test systems."""
import os,sys,itertools,json
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
from fractions import Fraction
import numpy as np

def inv(g,p):
    return np.linalg.inv(g+p*np.eye(len(g)))

def rebuild(x,y,z):
    g=x.T@x
    a=inv(g,2)
    b=inv(g,32)
    w=a@(x.T@y)
    t=np.stack([x.T@(x*m[:,None]) for m in z.T])
    j=np.stack([x.T@((y-x@w)*m[:,None]) for m in z.T])
    r=b@j
    return a,b,w,t,j,r,np.sum(j*r,axis=(1,2))

def update(state,x,y,z,sign):
    assert sign in (-1,1)
    a,b,w,t,j,r,s=state
    v=a@x;h=b@x
    d=1+sign*x@v;f=1+sign*x@h
    assert min(d,f)>0
    e=(y-x@w)/d
    u=z[:,None]*x[None,:]-t@v
    da=a-sign*np.outer(v,v)/d
    db=b-sign*np.outer(h,h)/f
    dw=w+sign*np.outer(v,e)
    dt=t+sign*z[:,None,None]*np.outer(x,x)
    dj=j+sign*u[:,:,None]*e[None,None,:]
    tmp=r+sign*(u@b)[:,:,None]*e[None,None,:]
    dr=tmp-sign*h[None,:,None]*(x@tmp)[:,None,:]/f
    ds=(dj*dr).sum((1,2))
    return da,db,dw,dt,dj,dr,ds

def separation():
    xs=[];gains=[]
    for parity in (-1,1):
        raw=list(itertools.product((-1,1),(-1,1),(-1,1),(0,1)))
        x=np.asarray([[1,i,j,i*j*parity,k] for i,j,k,c in raw],float)
        y=np.eye(2)[[c for i,j,k,c in raw]]
        z=x[:,1:]
        st=rebuild(x,y,z)
        xs.append(st)
        plus=update(st,np.ones(5),np.array([1.,0.]),np.ones(4),1)
        gains.append(plus[-1])
        assert np.allclose(plus[-1],rebuild(np.vstack((x,np.ones(5))),
              np.vstack((y,[1.,0.])),np.vstack((z,np.ones(4))))[-1],atol=1e-12,rtol=0)
    for i,(a,b) in enumerate(zip(*xs)):
        if i==3:assert np.max(abs(a-b))==32
        else:assert np.max(abs(a-b))<1e-12
    exact=[Fraction(558764,6812991),Fraction(15028,296217),Fraction(266348,6812991)]
    assert exact[0]>exact[1]>exact[2]
    assert np.max(abs(np.array(gains)-np.array(
        [[exact[0]]*3+[exact[1]],[exact[2]]*3+[exact[1]]],float)))<1e-12
    return list(map(str,exact))

def trial(seed):
    g=np.random.default_rng(seed)
    x=np.column_stack((np.ones(96),g.integers(0,2,(96,11))))
    y=np.eye(7)[g.integers(0,7,96)]
    z=2*x[:,1:]-1
    order=g.permutation(len(y))
    mask=np.zeros(len(y),bool)
    state=rebuild(x[mask],y[mask],z[mask])
    calls=0;switch=0
    for sign,indices in ((1,order),(-1,g.permutation(order))):
        for i in indices:
            assert mask[i]==(sign<0)
            mask[i]=sign>0
            prev=state[-1]
            state=update(state,x[i],y[i],z[i],sign)
            check=rebuild(x[mask],y[mask],z[mask])
            assert all(np.max(abs(a-b))<1e-9 for a,b in zip(check,state))
            if min(np.diff(np.sort(v))[-1] for v in (prev,check[-1]))>1e-8:
                calls+=1
                switch+=int(prev.argmax()!=state[-1].argmax())
    assert not mask.any()
    return calls,switch

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    seeds=16
    scores=np.asarray([trial(seed) for seed in range(seeds)]).sum(0)
    print(json.dumps(dict(fractional_gains=separation(),trials=seeds,
          comparisons=2*96*seeds,score_checks=2*96*seeds*11,
          separated=int(scores[0]),switches=int(scores[1])),indent=2))
