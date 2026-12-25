"""Independent hard evaluator using 65 complete plans with a risk schedule."""
import math
import numpy as np
from clarify_control import HIST,INDEX,PLANS,FIXED,require
from risk_curve import charge
from action_metrics import weights


def transform(t,z):
    return np.expm1(t*z)/t if t else z


def at_parent(z,t,r):
    y=np.log1p(t*z)/t if t else z
    return transform(r,y)


def enumerate_actions(world,p,eta):
    x=world.compatible*p[:,None,:]
    mass=x.sum(2)
    w=x/np.where(mass>0,mass,1.)[:,:,None]
    answer=np.empty((world.n,len(HIST)),int)
    cost=np.zeros_like(answer,dtype=float)
    for h,(m,s) in enumerate(HIST):
        a=transform(eta[m.bit_count()],charge(m)-world.gain)
        payoff=(w[:,h,None,:]@a).squeeze(1)
        answer[:,h]=payoff.argmin(-1)
        cost[:,h]=payoff.min(-1)
    def second(i,j,b):
        mask=1<<i
        s=b<<i
        first=INDEX[mask,s]
        m=mass[:,first]
        if j is None:
            y=cost[:,first]
        else:
            total=0.
            for c in (0,1):
                h=INDEX[mask|(1<<j),s|(c<<j)]
                total=total+mass[:,h]*at_parent(cost[:,h],eta[2],eta[1])
            y=total/np.where(m>0,m,1.)
        return m*at_parent(y,eta[1],eta[0])
    options=[cost[:,0]]
    for i,a,b in PLANS[1:]:
        options.append(second(i,a,0)+second(i,b,1))
    return answer,np.stack(options,1)


def report(world,p,eta,y,people):
    answer,loss=enumerate_actions(world,p,eta)
    weights_=weights(people)
    stats={}
    for name,n in [('stop',1),('preset',len(FIXED)),('feedback',len(PLANS))]:
        root=loss[:,:n].argmin(1)
        actions=[world.act(choice,answer,i,lambda j:int(world.bits[i,y[i],j]))
                 for i,choice in enumerate(root)]
        key,cost,mask=np.array(actions).T
        gains=world.gain[np.arange(len(y)),y,key]
        result=cost/256-gains
        stats[name]=dict(ce=-math.log(weights_@np.exp(result)),price=float(weights_@cost),
           joint=float(weights_@(key==y)),contingent=float(weights_@np.array(
              [PLANS[a][1]!=PLANS[a][2] for a in root])),
           model_ce=-math.log1p(weights_@loss[:,:n].min(-1)))
    return stats
