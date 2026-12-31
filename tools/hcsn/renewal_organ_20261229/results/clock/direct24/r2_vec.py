"""Development pairs only. Fixed terminal representation, no scenario input to the readout."""
from pathlib import Path
import numpy as np
from r2_tasks import HELDOUT_SCENARIOS as families
from clock_fast import table
def draw(rng,n,law):
    lat=np.ones((n,law.length),'i1')
    if law.hazard:lat[:,1:][rng.random((n,law.length-1))<law.hazard]=-1
    for j in law.switches:lat[:,j]*=-1
    truth=lat.cumprod(1,dtype='i1')
    x=truth*np.where(rng.random(truth.shape)<law.reliability,1,-1).astype('i1')
    return x,truth[:,-1]
def initial():
    bank=table()
    return bank[:,:,:,:2].copy(),bank[1,:,[0,3],0].T.reshape(4)
def trace(x,bank,decays):
    n,t=x.shape
    b=np.full((n,2,2),.5)
    a=b.copy()
    ewma=np.zeros((n,4))
    for j in range(t+1):
        s=x[:,j]if j<t else np.zeros(n,'i1')
        q=bank[s+1]
        b=q[:,:,0]*b+q[:,:,1]*a+q[:,:,2]
        a=q[:,:,3]*a+q[:,:,4]
        ewma=decays*ewma+(1-decays)*s[:,None]*np.array([1.,-1.,1.,-1.])
    u=np.stack([b[:,:,0]-b[:,:,1],a[:,:,0]-a[:,:,1]],axis=2).reshape(n,4)
    return u,ewma
def signs(z):return np.where(z>0,1,-1)
def trial(n):
    bank,decays=initial()
    print('decays',decays,flush=True)
    print('equi',trace(np.ones((1,512),'i1'),bank,decays))
    rng=np.random.default_rng(449936028)
    for law in families:
        x,y=draw(rng,n,law)
        h,e=trace(x,bank,decays)
        print(law.name)
        for v in (h,e):
            print('avg',np.round((v*y[:,None]).mean(0),6),'sd',np.round(v.std(0),6))
            z=v[:,0];base=(signs(z)==y).mean()
            print(round(base,6),[round(float((signs(z+w*v[:,2])==y).mean()-base),5) for w in (.03,.06,.125,.25,.5,1.,2.,4.)],flush=True)
