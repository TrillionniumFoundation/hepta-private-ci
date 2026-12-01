"""Same-rank, same-selection credit and standard radial kernel networks."""
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy.linalg import eigh, solve
from scipy.spatial.distance import cdist
from scipy.special import erfc, log_ndtr
from sklearn.model_selection import train_test_split
from verify import RolloverCell,Parameters,replace

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from finite_link import parse

CELL=RolloverCell(replace(Parameters(),dividend=.08-.23**2/2))
SIGMA=CELL.params.volatility
LIMIT=768
WIDTHS=(.35,.7,1.4,2.8)
RIDGES=(.001,.01,.1,1.,10.)


def kernel(distance,kind,width):
    r=distance/width
    if kind=='rbf':return np.exp(-r*r/2)
    if kind=='laplace':return np.exp(-r)
    f=erfc(r/np.sqrt(2))
    if kind=='passage':return f
    x=r*SIGMA
    a=np.sqrt(2*CELL.q)/SIGMA
    g=np.exp(a*x+log_ndtr(-r-a*SIGMA))+np.exp(-a*x+log_ndtr(-r+a*SIGMA))
    no=CELL.amortized+CELL.terminal
    loss=CELL.terminal*f+(CELL.amortized-CELL.recovery_value)*g
    return loss/(no-CELL.recovery_value)


def load(root):
    with zipfile.ZipFile(root/'pendigits.zip') as z:
        tr=np.loadtxt(io.BytesIO(z.read('pendigits.tra')),delimiter=',')
        te=np.loadtxt(io.BytesIO(z.read('pendigits.tes')),delimiter=',')
    sets=[('pendigits',tr[:,:-1],te[:,:-1],tr[:,-1].astype(int),te[:,-1].astype(int))]
    with zipfile.ZipFile(root/'japanese-vowels.zip') as z:
        train,y=parse(z,'train');test,yt=parse(z,'test')
    def features(waves):
        return np.array([np.concatenate([s.mean(0) for s in np.array_split(v,4)]+[v.std(0)]) for v in waves])
    sets.append(('vowels',features(train),features(test),y,yt))
    return sets


def centers(x,y,seed):
    if len(x)<=LIMIT:return np.arange(len(x))
    rng=np.random.default_rng(seed)
    parts=[rng.choice(np.where(y==c)[0],LIMIT//len(set(y)),replace=False) for c in np.unique(y)]
    out=np.concatenate(parts)
    more=np.setdiff1d(np.arange(len(x)),out)
    return np.concatenate([out,rng.choice(more,LIMIT-len(out),replace=False)])


def whiten(train,dev):
    mean=train.mean(0);std=train.std(0);std[std<1e-8]=1
    return (train-mean)/std,(dev-mean)/std


def fit_scores(train,y,other,kind,width,ridges,seed):
    ids=centers(train,y,seed);c=train[ids]
    # All distances, decompositions and ridge solves are counted for this arm.
    km=kernel(cdist(c,c),kind,width)
    eig,u=eigh(km,check_finite=False)
    keep=eig>eig.max()*1e-10
    transform=u[:,keep]/np.sqrt(eig[keep])[None,:]
    h=kernel(cdist(train,c),kind,width)@transform
    ht=kernel(cdist(other,c),kind,width)@transform
    average=h.mean(0); h-=average;ht-=average
    target=np.eye(y.max()+1)[y];bias=target.mean(0);target-=bias
    gram=h.T@h;target=h.T@target
    ee,uu=eigh(gram,check_finite=False)
    yt=uu.T@target;proj=ht@uu
    return [proj@(yt/(ee[:,None]+ridge))+bias for ridge in ridges],len(ids),int(keep.sum())


def run(seed,sets):
    outcomes=[]
    for name,x,xt,y,yt in sets:
        a,b=train_test_split(np.arange(len(x)),test_size=.22,stratify=y,random_state=seed)
        xa,xb=whiten(x[a],x[b]);full,hold=whiten(x,xt)
        median=float(np.median(cdist(xa[:min(len(xa),300)],xa[:min(len(xa),300)])))
        widths=np.asarray(WIDTHS)*median
        for kind in ('credit','passage','laplace','rbf'):
            t=time.perf_counter();validation=[]
            for width in widths:
                scores,n,r=fit_scores(xa,y[a],xb,kind,width,RIDGES,seed)
                for ridge,sc in zip(RIDGES,scores):
                    validation.append(dict(width=float(width),ridge=ridge,correct=int((sc.argmax(1)==y[b]).sum())))
            pick=max(validation,key=lambda v:v['correct'])
            select=time.perf_counter()-t;t=time.perf_counter()
            (pred,),n,r=fit_scores(full,y,hold,kind,pick['width'],[pick['ridge']],seed)
            final=time.perf_counter()-t
            outcomes.append(dict(seed=seed,dataset=name,kind=kind,selected=pick,validation=validation,
                                 selection_seconds=select,full_fit_and_test_seconds=final,centers=n,rank=r,
                                 correct=int((pred.argmax(1)==yt).sum()),test=len(yt),
                                 prediction_sha=hashlib.sha256(pred.astype('<f8').tobytes()).hexdigest()))
    return outcomes


if __name__=='__main__':
    values=load(Path(sys.argv[1]))
    for seed in (919,947,983):
        out=run(seed,values)
        Path('run-'+str(seed)+'.json').write_text(json.dumps(out,indent=2))
        print(json.dumps([(v['dataset'],v['kind'],v['correct'],v['test']) for v in out]),flush=True)
