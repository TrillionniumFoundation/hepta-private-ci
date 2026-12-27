"""Paired finite-precision stress test with independently softened gates and quantizers."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.study import save
from joint.check import read
from sender.allocation import weights
from sender.compare import readout
from sparse.channel import settings,transmit
from sparse.packet import BUDGETS,D
from sparse.evaluate import save_results
from softgate.study import HERE as SOFT,SEEDS
from softgate.relax import TAU,TQ,run as smooth

HERE=Path(__file__).resolve().parent
MODES=('hx','leak','dpcm')
VARIANTS={'original':(1.,1.),'gate':(4.,1.),'quantizer':(1.,4.),'joint':(4.,4.)}
PERTURB=('reference','reassoc','offset')
PAIRS=tuple((f'{size}/hx/{temp}/reference',f'{size}/hx/original/reference')
            for size in (48,75) for temp in ('gate','quantizer','joint'))


def train(X,w,b,m,omega,seed,variant):
    tg,tq=VARIANTS[variant]
    par=np.zeros((3,3,D))
    first=np.zeros_like(par);second=np.zeros_like(par)
    rng=np.random.default_rng(seed)
    par[2,0,0]=1.e-12
    trace=[]
    for j in range(1,49):
        batch=X[rng.integers(len(X),size=48)]
        losses=[]
        for i in range(3):
            val,g,_,_=smooth(batch,m,par[i],w,b,omega,grad=True,tau=tg*TAU,temp=tq*TQ)
            losses.append(val)
            first[i]=.9*first[i]+.1*g
            second[i]=.999*second[i]+(.001*g*g if i==1 else .001*g**2)
            par[i]-=.035*(first[i]/(1-.9**j))/(np.sqrt(second[i]/(1-.999**j))+1.e-8)
            par[i]=np.clip(par[i],-.5,.5)
        if j in (1,4,8,16,24,32,40,48):
            trace.append(dict(mode=m,limit=b[0],temp=variant,seed=seed,step=j,
                              arithmetic=np.max(abs(par[0]-par[1])),
                              offset=np.max(abs(par[0]-par[2])),loss=losses[0]))
    return par,trace


def lock(x,y,a,out,bproot):
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    X=k*(x[:,1:]-x[:,:1])
    omega=weights(x,y,a)
    omega/=omega.mean()
    ref=read(bproot/'lock.csv')
    trace=[];solutions=[]
    for m in MODES:
        for b in BUDGETS:
            w=settings(x,m,b[1],k)
            for variant in VARIANTS:
                result=[]
                for seed in SEEDS:
                    par,log=train(X,w,b,m,omega,seed,variant)
                    if variant=='original':
                        saved=next(r for r in ref if r['mode']==m and r['arm']=='full'
                                   and int(r['limit'])==b[0] and int(r['seed'])==seed)
                        p0=np.array([[float(saved[f'{label}{i:02}'])for i in range(D)]
                                     for label in ('priority','width','scale')])
                        np.testing.assert_allclose(par[0],p0,atol=1e-10,rtol=0.)
                    result.append(par)
                    trace.extend(log)
                for arm,par in zip(PERTURB,np.mean(result,axis=0)):
                    solutions.append(dict(mode=m,limit=b[0],temp=variant,arm=arm,
                              **{f'{key}{i:02}':float(v)for key,row in
                              zip(('priority','width','scale'),par)for i,v in enumerate(row)}))
                save(out/'trajectory.csv',trace)
                save(out/'parameters.csv',solutions)
                print('fit',m,b[0],variant,'max delta',log[-1]['arithmetic'],log[-1]['offset'],flush=True)


def evaluate(x,y,a,out):
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    solutions=read(out/'parameters.csv')
    assert len(solutions)==len(MODES)*len(BUDGETS)*len(VARIANTS)*len(PERTURB)
    records=[];scores={}
    for b in BUDGETS:
        for m in MODES:
            w=settings(x[:n],m,b[1],k)
            for temp in VARIANTS:
                for arm in PERTURB:
                    row=next(r for r in solutions if r['mode']==m and r['arm']==arm and
                             r['temp']==temp and int(r['limit'])==b[0])
                    theta,t,q=np.array([[float(row[f'{key}{i:02}'])for i in range(D)]
                                     for key in ('priority','width','scale')])
                    z,mask,size,err=transmit(x,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
                    key=f'{size}/{m}/{temp}/{arm}'
                    pred=readout(z,y[:n])
                    label=pred.argmax(1)
                    if arm=='reference':
                        m0,z0,lab0,p0=mask,z,label,pred
                    scores[key]=pred
                    records.append(dict(model=key,correct=np.sum(label==y[n:].argmax(1)),
                             event_change=np.mean(mask[n:]!=m0[n:]),
                             frame_change=np.mean(np.any(mask[n:]!=m0[n:],axis=2)),
                             rms=np.sqrt(np.mean((z[n:]-z0[n:])**2)),
                             label_change=np.sum(label!=lab0),score_rms=np.sqrt(np.mean((pred-p0)**2))))
    save(out/'effects.csv',records)
    save_results(out,'',scores,y[n:],a[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--evaluate-only',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    p.add_argument('--bp',type=Path,default=SOFT)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    x,y,a=data(args.root)
    if not args.evaluate_only:
        lock(x[:PREFIX],y[:PREFIX],a[:PREFIX],args.output,args.bp)
    if args.release:
        evaluate(x,y,a,args.output)
