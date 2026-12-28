"""Finite-temperature training and fresh evaluation of the hard policy."""
import json
from pathlib import Path
import math
import numpy as np
from soft import soft_policy, soft_late
from train_exact import GAMMA, law, population
from recourse import TILES, solve, layout
from sweep import screen


def train_step(w,data,temp):
    tab=law(w,*data)
    value,adj,expected,kl=soft_policy(tab,temp,h=5,grad=True)
    def vjp(j):
        v=w.astype(complex)
        v[j]+=1.e-22j
        return sum(float((a*z.imag).sum()) for a,z in zip(adj,law(v,*data),strict=True))/1.e-22
    return math.log(value/8)/GAMMA,np.array([vjp(j) for j in range(48)])/(GAMMA*value),expected,kl


def trial(seed):
    rng=np.random.default_rng(seed)
    w=rng.normal(0,.35,48)
    w[40:44]=[.7,.1,0.,0.]
    w[44:48]=[0.,0.,.25,.9]
    mm=vv=0.
    curve=[]
    for k in range(1,49):
        # Log-linear annealing in total-moment units.
        temp=.4*20**(-(k-1)/47)
        value,g,expected,kl=train_step(w,population(8,seed+10*k),temp)
        if k in [1,16,32,48]:
            curve.append(dict(step=k,temp=temp,risk=value,unpenalized=math.log(expected/8)/GAMMA,kl=kl))
        mm=.9*mm+.1*g
        vv=.99*vv+.01*g*g
        w-=.06*(mm/(1-.9**k))/(np.sqrt(vv/(1-.99**k))+1.e-7)
    tests=[]
    for j in range(2):
        data=population(16,seed+3000+j)
        plan=screen(law(w,*data),prices=(0.,.0005,.002))
        assert plan['finished']
        tests.append(dict(risk=math.log(plan['value']/16)/GAMMA,roots_evaluated=plan['considered']))
    return dict(seed=seed,curve=curve,tests=tests)


def audit():
    rng=np.random.default_rng(91121)
    mask=np.indices((8,)*4).reshape(4,-1).T
    x=rng.uniform(0.,4.,(4,8))
    worst=0.
    for cap in [4,51,100,772,1202,1220]:
        ids=mask[TILES[mask].sum(1)<=cap]
        cost=x[np.arange(4),ids].sum(1)
        for tau in [.001,.1,1.,20.]:
            val,grad=soft_late(x,cap,tau,True)
            w=np.exp((cost.min()-cost)/tau)
            r=cost.min()-tau*np.log(w.mean())
            ref=np.array([np.bincount(col,w/w.sum(),minlength=8) for col in ids.T])
            worst=max(worst,abs(float(val-r)),float(abs(grad-ref).max()))
    assert worst<1e-10
    data=population(8,110)
    w=rng.normal(0,.3,48)
    tab=law(w,*data)
    tau=.09
    value,g,expected,kl=train_step(w,data,tau)
    angles=np.eye(48)
    diff=[]
    for direction in angles:
        def f(step):
            return math.log(soft_policy(law(w+step*direction,*data),tau,h=5)/8)/GAMMA
        diff.append((f(1e-5)-f(-1e-5))/2e-5)
    err=float(abs(np.array(diff)-g).max())
    assert err<1.e-7
    base=solve(*tab,h=5)['value']
    count=int((layout(772)[1]+1).sum())
    ceiling=math.log(math.comb(8,5)*5*count)
    rows=[]
    for temp in [1.,.1,.01,.001,.0001]:
        obj,_,mean,pen=soft_policy(tab,temp,h=5,grad=True)
        assert base<=mean+1.e-10<=obj+2.e-10<=base+temp*ceiling+3.e-10
        rows.append(dict(temp=temp,exact=base,regularized=obj,unpenalized=mean,kl=pen))
    return dict(worst_late=worst,worst_param=err,feasible_masks=count,temperature=rows)


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]/'results'
    out=dict(check=audit(),training=[trial(s) for s in (9442,41157,60883)])
    print(json.dumps(out,indent=2,allow_nan=False))
