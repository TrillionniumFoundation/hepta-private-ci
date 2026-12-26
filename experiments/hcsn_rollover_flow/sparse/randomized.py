"""Monte Carlo evaluation of the actual one-packet stochastic policy."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from joint.inference import comparisons
from .packet import BUDGETS,D
from .train import PAIRS,Lottery,Teacher
from .channel import settings,transmit
from .evaluate import HERE,CORE

DRAWS=16


def run(root,out):
    x,y,who=data(root)
    n=PREFIX
    teacher=Teacher(x[:n],y[:n])
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    data_train=x[:n]
    x,y,who=x[n:],y[n:],who[n:]
    models=read(out/'training.csv')
    bank={};people=[];summary=[]
    for budget in BUDGETS:
        for m in CORE:
            w=settings(data_train,m,budget[1],k)
            trained=np.mean([[float(r[f'theta{i:02}'])for i in range(D)]
                       for r in models if int(r['events'])==budget[0] and r['mode']==m],axis=0)
            for kind,theta in [('plain',np.zeros(D)),('trained',trained)]:
                scores=[]
                for seed in range(DRAWS):
                    rng=np.random.default_rng(18919+seed)
                    policy=Lottery(rng,theta,len(x))
                    z,mask,size,err=transmit(x,m,k,w,budget,1.,policy=policy)
                    assert np.max(mask.sum(2))<=budget[0]
                    scores.append(teacher(z))
                a=np.stack(scores)
                correct=(a.argmax(2)==y.argmax(1))
                loss=np.sum((a-y)**2,axis=2)
                spread=np.sum((a-a.mean(0))**2,axis=2).mean()
                bias=np.sum((a.mean(0)-y)**2,axis=1).mean()
                assert abs(loss.mean()-spread-bias)<1.e-12
                key=f'{size}/{kind}/{m}'
                agg=np.stack([[correct[:,who==j].mean(),loss[:,who==j].mean()]for j in np.unique(who)])
                bank[key]=agg
                for j,(acc,risk) in enumerate(agg):
                    people.append(dict(model=key,actor=j,accuracy=acc,risk=risk))
                summary.append(dict(model=key,draws=DRAWS,accuracy=correct.mean(),risk=loss.mean(),
                                    variance=spread,bias_sq=bias,mc_se=loss.mean(1).std(ddof=1)/np.sqrt(DRAWS)))
                print(key,summary[-1]['accuracy'],summary[-1]['risk'],flush=True)
    save(out/'random_summary.csv',summary)
    save(out/'random_actors.csv',people)
    save(out/'random_paired.csv',comparisons('all',bank,PAIRS))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
