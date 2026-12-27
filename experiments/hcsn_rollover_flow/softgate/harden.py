"""Tied temperatures, fixed fitted parameters, and the finite-horizon deployment gap."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sparse.packet import BUDGETS,D
from sparse.channel import settings,transmit,select
from .study import MODES,HERE
from .relax import TAU,TQ,gate,run

FACTORS=(1.,.25,.0625,.015625,.00390625)


def bound_test():
    rng=np.random.default_rng(179)
    G=np.concatenate((rng.normal(0.,.12,(1000,D)),rng.uniform(-.1,.001,(100,D)),
                      np.zeros((1,D))))
    for budget in BUDGETS:
        limit=budget[0]
        hard=select(G,limit)
        ordered=np.sort(np.column_stack((G,np.zeros((len(G),limit)))),axis=1)[:,::-1]
        margin=ordered[:,limit-1]-ordered[:,limit]
        for factor in FACTORS:
            tau=TAU*factor
            a=gate(G,limit,tau)[0]
            diff=np.sum(G*(hard-a),axis=1)
            assert min(diff)>-1.e-8
            assert max(diff)<=tau*(D+limit)*np.log(2.)+1.e-8
            assert np.max((abs(hard-a).sum(1)*margin)/2.-diff)<1.e-8


def study(root,out):
    bound_test()
    x=data(root)[0][:PREFIX]
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    lock=read(out/'lock.csv')
    rows=[]
    for b in BUDGETS:
        for m in MODES:
            w=settings(x,m,b[1],k)
            par=np.mean([[[float(r[f'{key}{i:02}'])for i in range(D)]
                    for key in ('priority','width','scale')]for r in lock
                    if r['mode']==m and r['arm']=='full' and int(r['limit'])==b[0]],axis=0)
            theta,t,q=par
            z=x[:128]
            X=(z[:,1:]-z[:,:1])*k
            hard,mask,size,err=transmit(z,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
            for f in FACTORS:
                _,pred,slots,check=run(X,m,par,w,b,np.ones(D),tau=f*TAU,temp=f*TQ)
                outval=(z[:,:1]+pred/k).clip(0.,255.)
                gap=((outval-hard[:,1:])*k)**2
                rows.append(dict(limit=b[0],mode=m,factor=f,mean=gap.mean(),
                             median=np.median(gap.mean((1,2))),max=gap.mean((1,2)).max(),
                             slots=slots,hard=mask.sum(2).mean(),residual=check))
    save(out/'temperature.csv',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    study(args.root,args.output)
