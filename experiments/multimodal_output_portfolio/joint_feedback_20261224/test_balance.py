"""Validate the simultaneous improvement bound independently on simulated vectors."""
import numpy as np
from balance_opt import Balance,C,CREDITS,require
from test_forward import create
from resource_opt import aggregate


def exercise():
    q,w,_,g,d=create(seed=4208)
    rng=np.random.default_rng(35)
    tests=0
    worst=np.zeros(4)
    for mode in ('single','paired','blind'):
        for lock in ('fixed','open'):
            for s in CREDITS:
                t=Balance(q,w,g,np.full(8,.18),mode,lock,s)
                x,r=t.fit()
                worst[0]=max(worst[0],r['gap'])
                def value(u):
                    a,b=np.moveaxis(t.map@u,2,0)
                    charge=1+(a+b)@C-8*s*np.minimum(b[:,1],b[:,3])
                    require(charge.max()<=16+1e-10,'debit')
                    y=d[:,:,2]+a[:,:,None]*d[:,:,0]+b[:,:,None]*d[:,:,1]
                    quality=1-np.square(y).mean(2)
                    score=quality.sum(1)/8+quality.min(1)/2-(1+(charge-1)/16)/256
                    return np.r_[w@quality,aggregate(score,w,1.)[0]]
                base=value(t.anchor)
                exact=(value(x)-base)/(1-base)
                worst[1]=max(worst[1],abs(exact.min()-r['value']))
                for _ in range(8):
                    u=t.repair_cone(rng.random(t.d))
                    z=t.packed(u)
                    y=rng.normal(size=len(z))
                    h=1.e-6
                    delta=(t.residual(z+h*y)-t.residual(z-h*y))/(2*h)
                    jac=t.residual(z,True)
                    worst[2]=max(worst[2],abs(delta-jac@y).max())
                    worst[3]=max(worst[3],(t.residual(z+y)-t.residual(z)-jac@y).max())
                    gap,_=t.support(u)
                    require(t.gains(u).min()+gap>=exact.min()-1.e-10,'upper')
                    tests+=1
    require((worst<[2.e-7,1.e-12,2.e-8,1.e-11]).all(),'checks')
    return tests,worst


if __name__=='__main__':
    print(exercise())
