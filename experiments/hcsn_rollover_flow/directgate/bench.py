"""Paired CPU timing of actual HX training, including shared preparation and readout."""
from pathlib import Path
from time import process_time
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sender.allocation import weights
from sparse.channel import settings,transmit
from sparse.packet import BUDGETS,D
from sparse.train import Teacher
from softgate.study import SEEDS,fit as bptt,HERE as SOFT
from .study import HERE,bp_parameters
from .write import fit

REPS=3


def trial(x,y,who,b,method):
    t0=process_time()
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    omega=weights(x,y,who)
    omega/=omega.mean()
    base=settings(x,'hx',b[1],k)
    t1=process_time()
    if method=='write':
        par,_=fit(x,k,'hx',base,b,omega)
        first=process_time()-t1
    else:
        X=(x[:,1:]-x[:,:1])*k
        par=[]
        for j,seed in enumerate(SEEDS):
            par.append(bptt(X,'hx',base,b,omega,True,seed)[0])
            if j==0:
                first=process_time()-t1
        par=np.mean(par,axis=0)
    t2=process_time()
    theta,t,q=par
    z,mask,size,err=transmit(x,'hx',k*np.exp(q),base*np.exp(t+q),b,np.exp(theta-2*q))
    teacher=Teacher(z,y)
    t3=process_time()
    return par,dict(bytes=size,method=method,prepare=t1-t0,fit_first=first,fit=t2-t1,
                    packet_readout=t3-t2,total=t3-t0)


def run(root,out,bproot):
    x,y,a=data(root)
    bp=read(bproot/'lock.csv')
    direct=read(out/'lock.csv')
    rows=[]
    for b in BUDGETS:
        row=next(r for r in direct if r['mode']=='hx'and int(r['limit'])==b[0])
        refs={'write':np.array([[float(row[f'{nm}{i:02}'])for i in range(D)]
                       for nm in ('priority','width','scale')]),'bp':bp_parameters(bp,'hx',b)}
        for rep in range(REPS+1):
            methods=('write','bp') if rep%2==0 else ('bp','write')
            for method in methods:
                par,entry=trial(x[:PREFIX],y[:PREFIX],a[:PREFIX],b,method)
                np.testing.assert_allclose(par,refs[method],atol=1e-10,rtol=0.)
                print(b[0],rep,method,entry['total'],flush=True)
                if rep>0:
                    rows.append(dict(rep=rep,**entry))
    save(out/'timing.csv',rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    run(args.root,args.output,args.bp)
