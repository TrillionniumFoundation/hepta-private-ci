"""Cross four encoder fits with four separate readout subsets, on the historical holdout."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX
from joint.check import read
from joint.study import save
from sender.compare import readout
from sparse.channel import transmit
from sparse.packet import BUDGETS,D
from smoothing.counter import cumulative
from .study import HERE,FOLDS,SPLIT_SEED


def decompose(a,y):
    # Shape: four encoders x four readouts x examples x class scores.
    grand=a.mean((0,1))
    b=a.mean(1)-grand
    c=a.mean(0)-grand
    h=a-grand-b[:,None]-c[None,:]
    def norm(z):
        return np.sum(z*z,axis=-1)
    by_e=norm(b).mean(0)
    by_r=norm(c).mean(0)
    mix=norm(h).mean((0,1))
    base=norm(grand-y)
    overall=norm(a-y).mean((0,1))
    assert np.max(abs(overall-by_e-by_r-mix-base))<1e-11
    return dict(risk=overall,center=base,encoder=by_e,readout=by_r,coupled=mix)


def run(root,out):
    x,y,who=data(root)
    n=PREFIX
    fold=(np.random.default_rng(SPLIT_SEED).permutation(64)%4)[who[:n]]
    all_scores={}
    for e in FOLDS:
        coded={'raw':x}
        for r in read(out/f'lock{e}.csv'):
            b=next(p for p in BUDGETS if p[0]==int(r['limit']))
            size=20+(11*b[2]+7)//8
            mode=r['mode']
            key=f"{size}/{mode}/{r['temp']}"
            theta,t,q,w,k=np.array([[float(r[f'{name}{i:02}'])for i in range(D)]
                                   for name in ('priority','width','scale','base','k')])
            if mode=='dpcm':
                coded[key]=cumulative(x,k,w*np.exp(t),b,np.exp(theta))[0]
            else:
                coded[key]=transmit(x,mode,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))[0]
        for key,z in coded.items():
            bank=all_scores.setdefault(key,np.zeros((4,4,len(x)-n,4)))
            for r in FOLDS:
                train=np.flatnonzero(fold!=r)
                bank[e,r]=readout(np.r_[z[train],z[n:]],y[train])
        print('crossed encoder',e,flush=True)
    summary=[];people=[];cells=[]
    truth=y[n:]
    actor=who[n:]
    for model,z in all_scores.items():
        pieces=decompose(z,truth)
        summary.append(dict(model=model,**{k:v.mean()for k,v in pieces.items()}))
        for j,u in enumerate(np.unique(actor)):
            people.append(dict(model=model,actor=j,
                  **{k:v[actor==u].mean()for k,v in pieces.items()}))
        for i in FOLDS:
            for j in FOLDS:
                cells.append(dict(model=model,encoder=i,readout=j,
                                  risk=np.sum((z[i,j]-truth)**2,axis=1).mean(),
                                  accuracy=np.mean(z[i,j].argmax(1)==truth.argmax(1))))
    save(out/'factor.csv',summary)
    save(out/'factor_actors.csv',people)
    save(out/'factor_cells.csv',cells)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
