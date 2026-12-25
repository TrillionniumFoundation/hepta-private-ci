"""Controlled validation target and equal time checks on one fixed HX bank."""
from .route import (fit_dictionary, transform, Reduced, CLOCK, HERE, load,
                    np, risk, predict, csv)
from .study import save
from flow.paired import SEEDS
from scipy.special import softmax
from pathlib import Path
import argparse

SETTINGS={'av':(.1,.5,.44),'har':(.1,.13,.112),'digits':(.01,.2,.15)}
METHODS=('direct','joint','adam-0.01','adam-0.03','adam-0.1')


def step(f,a,e,o,pen):
    # Derivative of half the mean SSE plus a half ridge penalty on the head.
    q=np.sqrt(softmax(a))
    root=q[None,:,None]
    z=(f*root).reshape(len(f),-1)
    r=z@o-e
    g=z.T@r/len(f)
    marginal=.5*np.sum((g*o).reshape(len(q),-1),axis=1)
    return g+pen*o,marginal-(q*q)*marginal.sum()


def bench(root,task,seed):
    x,y,who,n,t=load(root,task,seed)
    pen,goal,strict=SETTINGS[task]
    begin=CLOCK()
    state,f=fit_dictionary(x[:n],task,'hx',seed)
    v=transform(x[n:t],task,'hx',state)
    prep=CLOCK()-begin
    rows=[]
    for method in np.random.default_rng(seed+157).permutation(METHODS):
        tick=CLOCK()
        def snap(j,w,c):
            loss=risk(predict(v,w,c),y[n:t])
            elapsed=CLOCK()-tick
            rows.append(dict(task=task,seed=seed,method=method,pen=pen,step=j,val_mse=loss,
                             shared_s=prep,opt_s=elapsed,total_s=prep+elapsed))
        if method in ('direct','joint'):
            u=Reduced(f,y[:n])
            if method=='joint':
                _,w,*_=u.train(pen)
            else:
                w=u.solution(np.full(8,.125),pen)[-1]
            snap(0,w,u.mean)
            continue
        rate=float(method.split('-')[1])
        p=np.zeros((f.shape[1]*f.shape[2],y.shape[1]))
        a=np.zeros(f.shape[1]);mean=y[:n].mean(0);e=y[:n]-mean
        m=[0.,0.];s=[0.,0.]
        rng=np.random.default_rng(seed+711)
        for j in range(1,481):
            b=rng.choice(n,128,replace=False)
            g=step(f[b],a,e[b],p,pen/n)
            for i,u in enumerate((p,a)):
                m[i]=.9*m[i]+.1*g[i]
                s[i]=.999*s[i]+.001*g[i]**2
                u-=rate*m[i]/(1-.9**j)/(np.sqrt(s[i]/(1-.999**j))+1.e-8)
            if j in (5,10,20,40,80,120,180,240,320,480):
                q=np.repeat(np.sqrt(softmax(a)),f.shape[-1])
                snap(j,q[:,None]*p,mean)
    return rows


def summarize(rows):
    out=[]
    for task,(pen,goal,strict) in SETTINGS.items():
        for method in METHODS:
            subset=[r for r in rows if r['method']==method and r['task']==task]
            for tag,target in [('loose',goal),('strict',strict),('equal',.05)]:
                accepted=[];best=[];totals=[]
                for seed in SEEDS:
                    group=[r for r in subset if int(r['seed'])==seed]
                    if tag=='equal':
                        good=[r for r in group if float(r['opt_s'])<=target]
                    else:
                        good=[r for r in group if float(r['val_mse'])<=target]
                    if good:
                        k=min(good,key=lambda r:float(r['val_mse'])) if tag=='equal' else good[0]
                        accepted.append(float(k['opt_s']))
                        totals.append(float(k['total_s']))
                        best.append(float(k['val_mse']))
                med=lambda a:np.median(a) if a else ''
                out.append(dict(task=task,method=method,criterion=tag,target=target,count=len(accepted),
                                opt_s=med(accepted),total_s=med(totals),loss=med(best)))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    trials=[]
    for task in SETTINGS:
        for seed in SEEDS:
            trials.extend(bench(args.root,task,seed))
        print(task,len(trials),flush=True)
        save(args.out/'cost.csv',trials)
    save(args.out/'cost_summary.csv',summarize(trials))
