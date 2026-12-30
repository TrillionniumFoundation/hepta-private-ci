"""Only authored image templates define this spatial calibration."""
from pathlib import Path
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_distill.compress import D,need,sha,quant

ARMS=('whole','center','height','axes','reverse')


def moments(x):
    n=x.shape[-1]
    need(x.shape[1:]==(n,n))
    a=x.astype('f8')
    sums=a.sum((1,2))
    need(sums.min()>0)
    m=np.stack([a.sum(2),a.sum(1)],1)/sums[:,None,None]
    pos=(np.arange(n)+.5)/n
    mu=m@pos
    var=np.sum(m*(pos-mu[:,:,None])**2,axis=2)+1/(12*n*n)
    need(np.all(var>0))
    return mu,np.sqrt(var)


def target():
    xy,y=D.pen_cell.prototypes(False)
    x,labels=D.rasterize(xy,y)
    u,s=moments(x)
    def average(z):
        return np.stack([z[labels==d].mean(axis=0) for d in range(10)]).mean(axis=0)
    return average(u),average(s)


def convert(x,ref,arm):
    need(arm in ARMS and x.shape[1:]==(28,28) and x.dtype==np.uint8)
    if arm=='whole':
        from mnist_replay.replay import reduce
        return reduce(x)
    mu,sigma=moments(x)
    goal,disp=ref
    if arm in ('height','axes'):
        scale=np.clip(disp/sigma,.75,1.75)
        if arm=='height':
            scale[:,1]=scale[:,0]
    else:
        scale=np.ones_like(sigma)
    center=mu if arm!='reverse' else 2*goal-mu
    # Pull each target cell back to the source and integrate overlap area.
    bounds=28*(center[:,:,None]+(np.arange(9)/8-goal[:,None])/scale[:,:,None])
    low=bounds[:,:,:-1,None]
    high=bounds[:,:,1:,None]
    j=np.arange(28)
    coeff=np.maximum(0,np.minimum(high,j+1)-np.maximum(low,j))/(high-low)
    need(np.max(coeff.sum(-1))<=1+1e-12)
    a=coeff[:,0]@x.astype('f8')@coeff[:,1].transpose(0,2,1)
    return np.rint(a*(16./255)).clip(0,16).astype('u1')
