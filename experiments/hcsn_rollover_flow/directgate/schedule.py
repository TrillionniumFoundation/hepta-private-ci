"""Same-priority and shorter single-seed controls for the local CPU measurement."""
import argparse
from pathlib import Path
from time import process_time
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sender.allocation import weights
from sender.compare import readout
from sparse.channel import settings,transmit
from sparse.evaluate import save_results
from sparse.packet import BUDGETS,D
from sparse.train import Teacher
from softgate.relax import run as relax
from softgate.study import SEEDS,HERE as SOFT
from .write import fit,starting
from .study import HERE

CHECKS=(8,16,48)
REPS=3
PAIRS=tuple((f'{size}/write',f'{size}/{start}{j}')for size in (48,75)
            for start in ('cold','warm')for j in CHECKS)


def path(x,k,w,b,omega,warm):
    t0=process_time()
    par=starting(omega) if warm else np.zeros((3,D))
    rng=np.random.default_rng(SEEDS[0])
    X=(x[:,1:]-x[:,:1])*k
    first=0.;second=0.;runs=[]
    for j in range(1,CHECKS[-1]+1):
        z=X[rng.integers(len(X),size=48)]
        g=relax(z,'hx',par,w,b,omega,grad=True)[1]
        first=.9*first+.1*g
        second=.999*second+.001*g**2
        par-=.035*(first/(1-.9**j))/(np.sqrt(second/(1.-.999**j))+1.e-8)
        par=np.clip(par,-.5,.5)
        if j in CHECKS:
            runs.append((('warm'if warm else 'cold')+str(j),par.copy(),process_time()-t0))
    return runs


def experiment(x,y,who,b,out,bproot):
    row=next(r for r in read(bproot/'lock.csv')if r['mode']=='hx' and r['arm']=='full'
             and int(r['limit'])==b[0] and int(r['seed'])==SEEDS[0])
    ref=np.array([[float(row[f'{key}{i:02}'])for i in range(D)]
                  for key in ('priority','width','scale')])
    records=[]
    models={}
    for rep in range(REPS+1):
        init=process_time()
        omega=weights(x,y,who)
        omega/=omega.mean()
        k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
        w=settings(x,'hx',b[1],k)
        prep=process_time()-init
        order=np.roll(['cold','warm','write'],rep)
        for kind in order:
            if kind=='write':
                start=process_time()
                par=fit(x,k,'hx',w,b,omega)[0]
                jobs=[('write',par,process_time()-start)]
            else:
                jobs=path(x,k,w,b,omega,kind=='warm')
            for method,par,secs in jobs:
                if method=='cold48':
                    np.testing.assert_allclose(ref,par,rtol=0.,atol=1.e-10)
                if method in models:
                    np.testing.assert_allclose(models[method],par,rtol=0.,atol=1.e-10)
                models[method]=par
                before=process_time()
                theta,t,q=par
                z,mask,size,err=transmit(x,'hx',k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
                predictor=Teacher(z,y)
                tail=process_time()-before
                if rep:
                    records.append(dict(model=f'{size}/{method}',rep=rep,prepare=prep,
                                        fit=secs,packet_readout=tail,total=prep+secs+tail))
        print('timed limit',b[0],'round',rep,flush=True)
    return records,[(b,m,p,k,w)for m,p in models.items()]


def run(root,out,bproot):
    x,y,who=data(root)
    n=PREFIX
    records=[];jobs=[]
    for b in BUDGETS:
        rows,designs=experiment(x[:n],y[:n],who[:n],b,out,bproot)
        records.extend(rows)
        jobs.extend(designs)
    save(out/'schedule.csv',records)
    pred={}
    for b,method,par,k,w in jobs:
        theta,t,q=par
        z,mask,size,err=transmit(x,'hx',k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
        key=f'{size}/{method}'
        pred[key]=readout(z,y[:n])
        times=[r['total']for r in records if r['model']==key]
        print(key,np.median(times),(pred[key].argmax(1)==y[n:].argmax(1)).sum())
    save_results(out,'schedule_',pred,y[n:],who[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    run(args.root,args.output,args.bp)
