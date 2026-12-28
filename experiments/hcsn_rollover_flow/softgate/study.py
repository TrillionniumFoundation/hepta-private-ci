"""BPTT of a smooth constrained codec, with true packet deployment afterward."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.study import save
from sender.compare import readout
from sender.allocation import weights
from sparse.channel import settings,transmit
from sparse.packet import BUDGETS,D
from sparse.evaluate import save_results
from .relax import run

HERE=Path(__file__).resolve().parent
NONLINEAR=('hx','poly','no_call','no_risk')
MODES=(*NONLINEAR,'leak','dpcm')
SEEDS=(6120,7831)
STEPS=48
PAIRS=tuple((f'{size}/full/hx',f'{size}/{key}')for size in (48,75)
          for key in ('initial/hx','fixed/hx','full/poly','full/no_call','full/no_risk',
                      'full/leak','full/dpcm'))


def fit(X,m,w,budget,omega,q_train,seed):
    rng=np.random.default_rng(seed)
    par=np.zeros((3,D));mom=0.;energy=0.;trace=[]
    for step in range(1,STEPS+1):
        batch=X[rng.integers(len(X),size=48)]
        loss,grad,slots,err=run(batch,m,par,w,budget,omega,grad=True)
        if not q_train:
            grad[2]=0.
        if m not in NONLINEAR:
            assert not grad[2].any()
        mom=.9*mom+.1*grad
        energy=.999*energy+.001*grad**2
        par-=.035*(mom/(1-.9**step))/(np.sqrt(energy/(1-.999**step))+1.e-8)
        par=np.clip(par,-.5,.5)
        trace.append(loss)
    return par,np.mean(trace[:8]),np.mean(trace[-8:])


def lock(x,y,who,out):
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    omega=weights(x,y,who)
    omega=omega/omega.mean()
    X=(x[:,1:]-x[:,:1])*k
    params=[];designs=[]
    for budget in BUDGETS:
        for m in MODES:
            w=settings(x,m,budget[1],k)
            designs.append((budget,m,w,'initial',np.zeros((3,D))))
            for arm in (('fixed','full') if m in NONLINEAR else ('full',)):
                result=[]
                for seed in SEEDS:
                    par,begin,end=fit(X,m,w,budget,omega,arm=='full',seed)
                    result.append(par)
                    params.append(dict(limit=budget[0],arm=arm,mode=m,seed=seed,first8=begin,last8=end,
                                       **{f'{label}{i:02}':v for label,t in zip(('priority','width','scale'),par)
                                       for i,v in enumerate(t)}))
                designs.append((budget,m,w,arm,np.mean(result,axis=0)))
                print('fit',budget[0],arm,m,flush=True)
    save(out/'lock.csv',params)
    return k,omega,designs


def run_study(root,out,release):
    x,y,who=data(root)
    n=PREFIX
    k,omega,designs=lock(x[:n],y[:n],who[:n],out)
    if not release:
        return
    X=(x[:,1:]-x[:,:1])*k
    rows=[];pred={}
    for budget,m,w,arm,par in designs:
        theta,t,q=par
        smooth,xhat,slots,check=run(X[n:],m,par,w,budget,omega)
        train_smooth=run(X[:n],m,par,w,budget,omega)[0]
        z,mask,size,err=transmit(x,m,k*np.exp(q),w*np.exp(t+q),budget,np.exp(theta-2*q))
        # Same clipping convention for the normalized smooth comparator.
        scaled=(z[n:,1:]-x[n:,:1])*k
        denoised=(x[n:,:1]+xhat/k).clip(0.,255.)
        soft=(denoised-x[n:,:1])*k
        name=f'{size}/{arm}/{m}'
        pred[name]=readout(z,y[:n])
        rows.append(dict(model=name,train_smooth=train_smooth,hold_smooth=smooth,
                    hold_smooth_clip=np.mean(omega*(soft-X[n:])**2),
                    hard=np.mean(omega*(scaled-X[n:])**2),
                    gap=np.mean(omega*(scaled-soft)**2),slots=slots,
                    actual=mask[n:].sum(2).mean(),gate_residual=check,packet_residual=err,
                    correct=np.sum(pred[name].argmax(1)==y[n:].argmax(1))))
        print(name,rows[-1]['correct'],flush=True)
    save(out/'distortion.csv',rows)
    save_results(out,'',pred,y[n:],who[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run_study(args.root,args.output,args.release)
