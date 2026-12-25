"""Why the one-sided threshold silences audio, and two threshold controls."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import PREFIX,data
from joint.study import save
from sender.compare import readout
from sender.allocation import weights
from .channel import settings,transmit,DT,CENTER
from .packet import BUDGETS
from .evaluate import HERE,CORE,save_results

PAIRS=tuple((f'{size}/{kind}/{method}',f'{size}/{base}/{other}')
            for size in (48,75)for kind in ('bilateral','renew')
            for method,base,other in [('hx','cross','hx'),('hx','task','hx'),
                                      ('hx',kind,'leak'),('hx',kind,'dpcm')])


def run(root,out):
    x,y,who=data(root)
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    task=weights(x[:n],y[:n],who[:n])
    rows=[]
    for kind,a in [('train',x[:n]),('holdout',x[n:])]:
        u=DT*k*(a[:,1:]-a[:,:1])
        for i in range(20):
            v=u[:,:,i]
            rows.append(dict(split=kind,channel=i,minimum=v.min(),maximum=v.max(),
                             below=np.mean(v.min(1)<=-CENTER),above=np.mean(v.max(1)>=CENTER)))
    save(out/'initial.csv',rows)
    pred={};activity=[]
    for budget in BUDGETS:
        for m in CORE:
            w=settings(x[:n],m,budget[1],k)
            for gate in ('task','cross','bilateral','renew'):
                z,active,size,err=transmit(x,m,k,w,budget,task,False if gate=='task' else gate)
                name=f'{size}/{gate}/{m}'
                pred[name]=readout(z,y[:n])
                silent=(DT*k*(x[n:,1:]-x[n:,:1])).min(1)>-CENTER
                if gate=='cross':
                    assert not np.any(active[n:].any(1)&silent)
                    assert silent[:,:10].all()
                activity.append(dict(model=name,bytes=size,check=err,
                                     events=active[n:].sum(2).mean(),audio=active[n:,:,:10].sum(2).mean(),
                                     empty=np.mean(active[n:].sum(2)==0)))
                print(name,(pred[name].argmax(1)==y[n:].argmax(1)).sum(),flush=True)
    save(out/'recover_activity.csv',activity)
    save_results(out,'recover_',pred,y[n:],who[n:],PAIRS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
