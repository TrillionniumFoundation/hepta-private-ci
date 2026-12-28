"""Break-even price for any adaptive refresh, allowing the scheduler to know the label."""
import math
import numpy as np
from action_metrics import require
from successor_metrics import FEE
from test_hits import hits


def frontier(base,u,first,v,late,labels,w):
    # Remove the common 33 units. Every continuation increment is strictly positive.
    rem=7+FEE[:,None,None]+np.r_[1,FEE]
    other=np.where(np.eye(5,dtype=bool)[:,1:],late[:,:,:,None],base[:,None,None,None])
    mark=(np.arange(first.shape[-1])==labels[...,None])
    t=np.where(np.eye(4,dtype=bool)[:,None,None],mark[...,None,None],other)
    once=hits(base)
    branches=hits(t)
    legal=~np.eye(5,dtype=bool)[1:,None,:]
    def losses(mult):
        price=branches*np.exp(rem*mult/256)
        reachable=np.where(legal,price,np.inf)
        opt=(first*reachable.min(-1)).sum(-1).min(-1)
        actual=once*u[:,0]+(price*v*first[...,None]*u[:,1:,None,None]).sum((1,2,3))
        return opt,actual
    def ce(x):
        return -math.log(w@x)-33/256
    locut=losses(0)[0]<once
    lo=np.zeros((len(w),1,1,1))
    hi=lo+24.
    require((losses(hi)[0]>once).all(),'bracket')
    for _ in range(50):
        mid=(lo+hi)*.5
        cond=(losses(mid)[0]<once)[:,None,None,None]
        lo=np.where(cond,mid,lo)
        hi=np.where(cond,hi,mid)
    require((losses(hi)[0]>=once).all() and
         (losses(lo)[0][locut]<=once[locut]).all(),'bisect')
    grid=[]
    for x in (0.,.125,.25,.5,.75,1.):
        opt,user=losses(x)
        grid.append(dict(mult=x,upper=ce(np.minimum(opt,once)),policy=ce(user),
                         favorable=int(sum(opt<once)),mass=float(w@(opt<once))))
    require(all(b['upper']<=a['upper']+1e-13 for a,b in zip(grid,grid[1:])),'price')
    return dict(stop=ce(once),last_crossing=[float(lo.max()),float(hi.max())],
           zero_capacity=int(sum(~locut)),grid=grid)


def test():
    # One available first success, no gains from a second attempt.
    n=8
    base=np.zeros((n,4))
    f=np.zeros((n,4,2))
    f[:,:,1]=1
    f[:,0]=[1.,0.]
    u=np.zeros((n,5))
    u[:,0]=1
    v=np.zeros((n,4,2,5))
    v[:,:,:,0]=1
    late=np.zeros((n,4,2,4))
    y=np.zeros((n,4),int)
    z=frontier(base,u,f,v,late,y,np.ones(n)/n)
    require(abs(z['last_crossing'][0]-256/(12*8))<1e-12,'price')
    v0=frontier(base,u,f[...,::-1].copy()*0+np.array([0.,1.]),v,late,y,np.ones(n)/n)
    require(v0['last_crossing'][0]==0 and v0['zero_capacity']==n,'price floor')
    print('free, ineffective and analytic crossing checked')


if __name__=='__main__':
    test()
