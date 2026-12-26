"""Eligibility of an inverse-filtered channel. Estimate activation sensitivity locally."""
from local import (train, data, roll, initialize, np, D, V, T, Path, sys, clock)
from receiver import Receiver
import json


def shifted(op,p,f,depth,scale):
    now,y,m,v=f
    scores=v@p["h"]+p["b"]
    scores-=scores.max(1,keepdims=True)
    np.exp(scores,out=scores)
    scores/=scores.sum(1,keepdims=True)
    scores[np.arange(len(scores)),y]-=1.
    scores/=len(y)
    g=(scores@p["h"].T)*(1-v*v)
    dh=v.T@scores
    db=scores.sum(0)
    # First-order inverse transfer is identity. Build causal lagged features.
    dw=m.T@g
    de=op.scatter(now,g.reshape(-1,T,D))
    for lag in range(1,depth+1):
        ids=np.zeros_like(now)
        prev=np.zeros_like(m)
        ids[:,lag:]=now[:,:-lag]
        prev.reshape(-1,T,D)[:,lag:]=m.reshape(-1,T,D)[:,:-lag]
        g=scale*(g@p["w"].T)
        g.reshape(-1,T,D)[:,:lag]=0
        dw+=prev.T@g
        de+=op.scatter(ids,g.reshape(-1,T,D))
    return dict(e=de,w=dw,h=dh,b=db)


def solve(op,rows,seed,n,b,rate,depth,scale,sender='equal'):
    p=initialize(rows)
    indices=np.random.default_rng(seed*173).permutation(len(rows))[:n*b].reshape(n,b)
    a,r=[{k:np.zeros_like(v) for k,v in p.items()} for _ in range(2)]
    for j,ix in enumerate(indices,1):
        f=roll(op,sender,p,rows[ix],True)
        grad=shifted(op,p,f,depth,scale)
        old={k:v.copy() for k,v in p.items()}
        train.update(p,grad,a,r,j,n)
        factor=rate*min(1.,j/12)/min(1.,j/32)
        for k in p:
            p[k][:]=old[k]+factor*(p[k]-old[k])
    return p


GRID=[
    (144,32,12.,0,0.),(144,32,12.,1,.75),(144,32,12.,2,.65),
    (224,24,12.,1,.75),(224,24,16.,1,.75),(256,16,12.,1,.75),
    (256,16,18.,1,.55),(224,24,16.,2,.55)
]


if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op=Receiver()
    results=[]
    for cfg in GRID:
        start=clock()
        p=solve(op,rows,13,*cfg)
        valid_loss,_=train.evaluate(op,"decode",p,valid)
        rec=dict(settings=cfg,val=float(valid_loss.mean()),cpu_s=clock()-start)
        print(rec,flush=True)
        results.append(rec)
        Path(sys.argv[2]).write_text(json.dumps(results,allow_nan=False,indent=2)+"\n")
