"""Sensitivity of historical holdout results to omitting one development fold."""
import argparse
from pathlib import Path
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save,reports
from sender.compare import readout
from sparse.channel import transmit
from sparse.packet import BUDGETS,D
from smoothing.counter import cumulative
from .study import HERE,FOLDS,SPLIT_SEED


def run(root,out):
    x,y,a=data(root)
    n=PREFIX
    fold=(np.random.default_rng(SPLIT_SEED).permutation(64)%4)[a[:n]]
    bank={};scores=[]
    for f in FOLDS:
        train=np.flatnonzero(fold!=f)
        assert set(a[train]).isdisjoint(set(a[n:]))
        z=np.r_[x[train],x[n:]]
        pred={'raw':readout(z,y[train])}
        for r in read(out/f'lock{f}.csv'):
            b=next(p for p in BUDGETS if p[0]==int(r['limit']))
            size=20+(11*b[2]+7)//8
            mode=r['mode']
            key=f"{size}/{mode}/{r['temp']}"
            theta,t,q,w,k=np.array([[float(r[f'{name}{i:02}'])for i in range(D)]
                                   for name in ('priority','width','scale','base','k')])
            if mode=='dpcm':
                u=cumulative(z,k,w*np.exp(t),b,np.exp(theta))[0]
            else:
                u=transmit(z,mode,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))[0]
            pred[key]=readout(u,y[train])
        for role,sl in [('all',slice(None)),('familiar',slice(324)),('new',slice(324,None))]:
            partial={key:z[sl] for key,z in pred.items()}
            summary=reports(role,partial,y[n:][sl],a[n:][sl])[0]
            scores.extend([dict(fold=f,**r)for r in summary])
        for name,z in pred.items():
            bank.setdefault(name,[]).append(z)
    save(out/'transfer.csv',scores)
    rows=[];actors=[]
    for model,v in bank.items():
        pred=np.stack(v)
        yy=y[n:]
        label=pred.argmax(2)
        hit=label==yy.argmax(1)
        loss=np.sum((pred-yy)**2,axis=2)
        spread=np.sum((pred-pred.mean(0))**2,axis=2).mean(0)
        center=np.sum((pred.mean(0)-yy)**2,axis=1)
        assert np.max(abs(loss.mean(0)-center-spread))<1.e-11
        changed=np.any(label!=label[:1],axis=0)
        for j,i in enumerate(np.unique(a[n:])):
            ix=a[n:]==i
            actors.append(dict(model=model,actor=j,accuracy=hit[:,ix].mean(),risk=loss[:,ix].mean(),
                         variance=spread[ix].mean(),center_error=center[ix].mean(),discordance=changed[ix].mean()))
        rows.append(dict(model=model,accuracy=hit.mean(),accuracy_low=hit.mean(1).min(),
                         accuracy_high=hit.mean(1).max(),risk=loss.mean(),variance=spread.mean(),
                         center_error=center.mean(),discordance=changed.mean()))
    save(out/'transfer_summary.csv',rows)
    save(out/'transfer_actors.csv',actors)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
