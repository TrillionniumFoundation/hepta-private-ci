"""Score-function training for genuinely hard, bandwidth-limited events."""
from pathlib import Path
import argparse
import numpy as np
from scipy.linalg import solve
from joint.frame import PREFIX,data,kernel,shape,acoustic
from joint.study import save
from sender.compare import readout
from .channel import settings,transmit,encode
from .packet import D,BUDGETS
from .evaluate import HERE,CORE,save_results

SEEDS=(831,919,1727)
STEPS=96
PAIRS=tuple((f'{size}/trained/{m}',f'{size}/{alt}/{q}')
            for size in (48,75)
            for m,alt,q in [('hx','plain','hx'),('leak','plain','leak'),
                            ('dpcm','plain','dpcm'),('hx','trained','leak'),
                            ('hx','trained','dpcm')])


def features(x):
    return acoustic(x[:,:,:10]),shape(x[:,:,:10]),shape(x[:,:,10:])


class Teacher:
    """Frozen readout fitted on the other three development actor folds."""
    def __init__(self,x,y):
        self.mu=y.mean(0)
        self.parts=[]
        gram=0.
        for z in features(x):
            gram=gram+.5*kernel(z,len(x))
            a=z.mean(0);b=np.maximum(z.std(0),1e-7)
            u=np.clip((z-a)/b,-4.,4.)
            self.parts.append((a,b,u.T/u.shape[1],np.mean(u*u,axis=1)))
        self.alpha=solve(gram+.5*np.eye(len(x)),y-self.mu,assume_a='pos')
    def __call__(self,x):
        gram=0.
        for z,(a,b,U,d) in zip(features(x),self.parts,strict=True):
            u=np.clip((z-a)/b,-4.,4.)
            delta=np.maximum(0.,np.mean(u*u,axis=1)[:,None]+d[None,:]-2*u@U)
            gram+=.25*(np.exp(-delta/3.)+np.exp(-delta))
        return self.mu+gram@self.alpha


def probabilities(goods,theta):
    r=np.maximum(goods,0.)*np.exp(theta)
    den=r.sum(1,keepdims=True)
    return np.divide(r,den,out=np.zeros_like(r),where=den>0.)


class Lottery:
    def __init__(self,rng,theta,n):
        self.rng=rng
        self.theta=theta
        self.score=np.zeros((n,D))

    def __call__(self,gain,limit):
        left=gain.copy()
        chosen=np.zeros_like(left,bool)
        for _ in range(limit):
            p=probabilities(left,self.theta)
            rows=np.flatnonzero(p.sum(1)>0)
            if not len(rows):
                break
            cdf=np.cumsum(p[rows],axis=1)
            # Normalize after accumulation to avoid a floating-point tail.
            val=self.rng.random(len(rows))*cdf[:,-1]
            j=(cdf<=val[:,None]).sum(1)
            assert np.all(left[rows,j]>0)
            chosen[rows,j]=True
            left[rows,j]=0.
            self.score-=p
            self.score[rows,j]+=1.
        return chosen


def sample(x,y,teacher,mode,k,w,budget,rng,theta):
    lotto=Lottery(rng,theta,len(x))
    h=encode(x,mode,k,w,budget,1.,policy=lotto)[2]
    z=np.concatenate([x[:,:1],h],axis=1).clip(0.,255.)
    loss=np.sum((y-teacher(z))**2,axis=1)
    return loss,lotto.score


def batch_grad(x,y,teacher,mode,k,w,budget,rng,theta):
    # Independent paired trajectories condition on identical clips and labels.
    n=len(x)
    loss,score=sample(np.tile(x,(2,1,1)),np.tile(y,(2,1)),teacher,
                      mode,k,w,budget,rng,theta)
    grad=.5*np.mean((loss[:n]-loss[n:])[:,None]*(score[:n]-score[n:]),axis=0)
    assert abs(grad.sum())<1.e-10
    return grad,loss.mean()


def folds(x,y,who):
    parts=[]
    which=(np.random.default_rng(915613).permutation(64)%4)[who]
    for j in range(4):
        hide=which==j
        teacher=Teacher(x[~hide],y[~hide])
        ref=readout(np.r_[x[~hide],x[hide][:7]],y[~hide])
        np.testing.assert_allclose(teacher(x[hide][:7]),ref,rtol=0.,atol=1e-10)
        parts.append((x[hide],y[hide],teacher))
    return parts


def train(parts,mode,k,w,budget,seed):
    rng=np.random.default_rng(seed)
    theta=np.zeros(D)
    m=0.;v=0.;log=[]
    for step in range(1,STEPS+1):
        x,y,teacher=parts[(step-1)%4]
        ix=rng.integers(0,len(x),size=48)
        g,loss=batch_grad(x[ix],y[ix],teacher,mode,k,w,budget,rng,theta)
        m=.9*m+.1*g
        v=.999*v+.001*g*g
        theta-=.04*(m/(1.-.9**step))/(np.sqrt(v/(1.-.999**step))+1e-8)
        theta-=theta.mean()
        theta=np.clip(theta,-3.,3.)
        log.append(loss)
    return theta,np.mean(log[:16]),np.mean(log[-16:])


def fit(x,y,who,out):
    parts=folds(x,y,who)
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    lock=[];models=[]
    for budget in BUDGETS:
        for mode in CORE:
            w=settings(x,mode,budget[1],k)
            runs=[]
            for seed in SEEDS:
                theta,initial,final=train(parts,mode,k,w,budget,seed)
                runs.append(theta)
                lock.append(dict(events=budget[0],mode=mode,seed=seed,steps=STEPS,
                                 initial16=initial,final16=final,
                                 **{f'theta{i:02}':p for i,p in enumerate(theta)}))
            models.append((budget,mode,w,np.mean(runs,axis=0)))
            print('trained',budget[0],mode,flush=True)
    save(out/'training.csv',lock)
    return k,models


def run(root,out,release):
    x,y,actor=data(root)
    n=PREFIX
    k,models=fit(x[:n],y[:n],actor[:n],out)
    if not release:
        return
    pred={};rows=[]
    for budget,mode,w,theta in models:
        for kind,prio in [('plain',1.),('trained',np.exp(theta))]:
            z,m,size,err=transmit(x,mode,k,w,budget,prio)
            key=f'{size}/{kind}/{mode}'
            pred[key]=readout(z,y[:n])
            rows.append(dict(model=key,bytes=size,check=err,
                             events=m[n:].sum(2).mean(),audio=m[n:,:,:10].sum(2).mean()))
            print(key,(pred[key].argmax(1)==y[n:].argmax(1)).sum(),flush=True)
    save(out/'train_activity.csv',rows)
    save_results(out,'train_',pred,y[n:],actor[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.release)
