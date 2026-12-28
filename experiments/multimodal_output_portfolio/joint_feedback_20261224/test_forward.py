"""Analytic and finite checks of observation rights and conditional aggregation."""
import numpy as np
from forward_opt import Paid,flags,patterns,RISKS,MODES,CAP,PRICE,solve
from resource_opt import require,aggregate,C


def create(seed=91):
    rng=np.random.default_rng(seed)
    n=19
    g=np.arange(n)%4
    w=rng.uniform(.05,1,n)
    w/=w.sum()
    base=rng.uniform(.2,.8,(n,4,1,7))
    target=rng.uniform(0,1,(n,4,1,7))
    left=.3*target+.7*rng.random(target.shape)
    right=.7*target+.3*rng.random(target.shape)
    d=np.concatenate([left-base,right-base,base-target],axis=2)
    return (d@d.swapaxes(-1,-2))/7,w,g//2,g,d


def run():
    q,w,f,g,d=create()
    rng=np.random.default_rng(617)
    trials=0
    worst=np.zeros(4)
    for mode in MODES:
        for risk in RISKS:
            for code in patterns(mode):
                t=Paid(q,w,f,g,mode,4,risk,code)
                x=t.project(rng.random(t.d))
                a,b=np.moveaxis(t.map@x,2,0)
                paid=flags(code)[f]
                require(not b[paid==0].any() and np.max((a+b)@C+4*paid)<=CAP+1e-11,'reserves')
                r=d[:,:,2]+a[:,:,None]*d[:,:,0]+b[:,:,None]*d[:,:,1]
                quality=1-np.square(r).mean(2)
                exact=quality.sum(1)/8+quality.min(1)/2-(4*paid+PRICE*(a+b)@C)/256
                row,v=t.measure(x)
                worst[0]=max(worst[0],abs(exact-v).max())
                if risk in ('fixed','neutral'):
                    worst[0]=max(worst[0],abs(row['value']-aggregate(exact,w,float(risk=='fixed'))[0]))
                # Change all unobserved cue labels and proposal directions after a stop.
                alt=g.copy()
                alt[paid==0]^=1
                e=d.copy()
                e[paid==0,:,1,:]=2.
                modified=Paid(e@e.swapaxes(-1,-2)/7,w,f,alt,mode,4,risk,code)
                worst[1]=max(worst[1],abs(modified.assess(x)[0]-row['value']))
                y=rng.random(len(w))
                z=rng.normal(size=len(w))
                val,grad=t.aggregate(y)
                step=1.e-6
                diff=(t.aggregate(y+step*z)[0]-t.aggregate(y-step*z)[0])/(2*step)
                worst[2]=max(worst[2],abs(grad@z-diff))
                worst[3]=max(worst[3],t.aggregate(y+z)[0]-val-grad@z)
                trials+=1
    require(np.all(worst<np.array([1e-12,1e-12,1e-8,1e-11])),'derivatives')
    gaps=[]
    for mode in MODES:
        for risk in RISKS:
            x,s=solve(q,w,f,g,mode,1,risk,[])
            require(0<=s['gap']<=2.e-7,'support')
            gaps.append(s['gap'])
            for code in patterns(mode):
                t=Paid(q,w,f,g,mode,1,risk,code)
                row=s['options'][code]
                for _ in range(28):
                    y=t.project(rng.random(t.d))
                    require(t.assess(y)[0]<=row['value']+row['gap']+1e-11,'finite upper bound')
    print(trials,'filtrations',worst,'max gap',max(gaps))


if __name__=='__main__':
    run()
