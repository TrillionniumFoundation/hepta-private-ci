"""Fit the free query coordinates from a grid-score objective. No puzzle input."""
import math
import numpy as np
import time
STEPS=256
DIRECTIONS=((1,0),(0,-1),(0,1),(-1,0))
def structure(weights):
    w={k:m.copy() for k,m in weights.items()}
    c=np.arange(30)-14
    for key,j in [('emb.row',1),('emb.col',2)]:
        w[key][:30,j]=c
        w[key][:30,3]=c*c-112
    w['L0.Wk'][0,3:32:8]=1
    return w

def problem(w,n):
    # Each coefficient changes one input column times one key column.
    dr,dc=DIRECTIONS[n]
    row,col=np.divmod(np.arange(900),30)
    h=(w['emb.row'][row]+w['emb.col'][col]+w['emb.char'][0])[:,:4].astype(float)
    key=h@w['L0.Wk'][:4,8*n:8*n+4].astype(float)
    assert np.all(key[:,3]==1)
    a=1 if dr else 2
    i=np.array([1,2,0,0,0,a,3])
    j=np.array([0,1,a-1,2,3,3,3])
    xx=h[:,i]
    yy=key[:,j]
    target=36.*(1.-(row[:,None]+dr-row[None,:])**2-(col[:,None]+dc-col[None,:])**2)
    gram=(xx.T@xx)*(yy.T@yy)
    scale=np.sqrt(gram.diagonal())
    b=((target@yy)*xx).sum(0)
    mask=j+8*n
    base=w['L0.Wq'][i,mask].astype(float)
    return dict(i=i,j=mask,x=xx,y=yy,goal=target,gram=gram/np.outer(scale,scale),
                scale=scale,b=b/scale,base=base*scale)
def train(weights,backend):
    if backend not in ('torch','numpy'):raise ValueError(backend)
    w=structure(weights)
    cpu=time.process_time()
    diag=[]
    for n in range(4):
        d=problem(w,n)
        m=d['gram'];b=d['b'];u=d['base']
        lo,*_,hi=np.linalg.eigvalsh(m)
        assert 0<lo<=hi
        rate=2/(lo+hi)
        if backend=='torch':
            import torch
            z=torch.tensor(u,requires_grad=True)
            g=torch.tensor(m);t=torch.tensor(b)
            for _ in range(STEPS):
                val=.5*(z@(g@z))-t@z
                val.backward()
                with torch.no_grad():
                    z-=rate*z.grad
                    z.grad=None
            u=z.detach().numpy()
        else:
            for _ in range(STEPS):
                u-=rate*(m@u-b)
        change=u/d['scale']
        w['L0.Wq'][d['i'],d['j']]=change
        err=(d['x']*change)@d['y'].T-d['goal']
        diag.append(dict(min_eig=float(lo),max_eig=float(hi),bound=float((hi-lo)/(hi+lo)),
                    max_score_error=float(abs(err).max()),rms=float(np.linalg.norm(err)/900)))
        del d
    return w,dict(method=backend,steps=STEPS,heads=diag,cpu_s=time.process_time()-cpu)
