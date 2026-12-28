"""Arithmetic reassociation diagnostic for the two BP runs. No model selection."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.study import save
from joint.check import read
from sender.allocation import weights
from sender.compare import readout
from sparse.channel import settings,transmit
from sparse.packet import D,BUDGETS
from softgate.study import SEEDS,HERE as SOFT
from softgate.relax import run as smooth
from .study import HERE


def paired(X,w,b,omega,seed):
    par=np.zeros((2,3,D))
    first=np.zeros_like(par)
    second=np.zeros_like(par)
    rng=np.random.default_rng(seed)
    trace=[]
    for j in range(1,49):
        batch=X[rng.integers(len(X),size=48)]
        for i in range(2):
            g=smooth(batch,'hx',par[i],w,b,omega,grad=True)[1]
            first[i]=.9*first[i]+.1*g
            second[i]=.999*second[i]+(.001*g**2 if i==0 else .001*g*g)
            par[i]-=.035*(first[i]/(1-.9**j))/(np.sqrt(second[i]/(1-.999**j))+1.e-8)
            par[i]=np.clip(par[i],-.5,.5)
        trace.append(dict(limit=b[0],seed=seed,iteration=j,
                          max_delta=np.max(abs(par[0]-par[1])),rms=np.sqrt(np.mean((par[0]-par[1])**2))))
    return par,trace


def run(root,out,bproot):
    x,y,who=data(root)
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    omega=weights(x[:n],y[:n],who[:n])
    omega/=omega.mean()
    X=k*(x[:n,1:]-x[:n,:1])
    lock=read(bproot/'lock.csv')
    trace=[];summary=[]
    for b in BUDGETS:
        w=settings(x[:n],'hx',b[1],k)
        pairs=[]
        for seed in SEEDS:
            pair,log=paired(X,w,b,omega,seed)
            saved=next(r for r in lock if r['mode']=='hx' and r['arm']=='full'
                       and int(r['limit'])==b[0] and int(r['seed'])==seed)
            ref=np.array([[float(saved[f'{label}{i:02}'])for i in range(D)]
                          for label in ('priority','width','scale')])
            np.testing.assert_allclose(pair[0],ref,atol=1e-10,rtol=0.)
            pairs.append(pair)
            trace.extend(log)
        for i,(theta,t,q) in enumerate(np.mean(pairs,axis=0)):
            z,mask,size,err=transmit(x,'hx',k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
            pred=readout(z,y[:n])
            summary.append(dict(bytes=size,arithmetic='square_first'if i==0 else 'multiply_left',
                                correct=np.sum(pred.argmax(1)==y[n:].argmax(1)),
                                risk=np.sum((pred-y[n:])**2,axis=1).mean()))
    save(out/'arithmetic.csv',trace)
    save(out/'arithmetic_summary.csv',summary)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    run(args.root,args.output,args.bp)
