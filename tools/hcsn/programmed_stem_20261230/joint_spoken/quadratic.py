"""Aggregate quadratic readout via the dual ridge system. No support samples at inference."""
import numpy as np
from assign import simple,rank,summary,gate
from waveform import need,pin

QW=8192
DIM=138
SCALE=.35
WIDTH=1.
REG=.15


def front(f,kind='joint',spread=True,level=SCALE):
    mean=lambda a: a.mean(1) if spread else a[:,1]
    a=mean(f['signed']).reshape(-1,8,48)
    if kind in ('ordinary','fixed'):
        h=mean(f['acoustic'])
    elif kind=='delta': h=a[:,:,:16]
    else:h=a[:,:,:16]+.25*a[:,:,32:]
    v=simple(h.reshape(len(a),128))
    taps=mean(f['aligned'])
    taps=simple(taps-taps.mean(1,keepdims=True))
    if kind in ('ordinary','separate','delta'):taps*=0
    if kind=='rotate':taps=np.roll(taps,1,axis=1)
    if kind=='mute':taps*=0
    out=np.column_stack((v,level*taps))
    if kind=='mute':return out/np.sqrt(1+level**2)
    return simple(out)


def write(x,y,reg=REG,width=WIDTH):
    # K(a,b) = .1 + width*inner + inner^2. Ten logit surfaces.
    gram=x@x.T
    k=.1+width*gram+gram*gram
    c=np.linalg.solve(k+np.eye(len(k))*reg,np.eye(10)[y])
    u,v=np.triu_indices(x.shape[1])
    terms=[]
    for col in c.T:
        pair=x.T@(x*col[:,None])
        terms.append(pair[u,v]*np.where(u==v,1.,2.))
    w=np.vstack((.1*c.sum(0),width*x.T@c,np.array(terms).T))
    q=np.rint(QW*w)
    need(abs(q).max()<32768)
    return q.astype('<i2'),c


def infer(x,w):
    u,v=np.triu_indices(x.shape[1])
    result=[]
    for n in range(0,len(x),64):
        z=x[n:n+64]
        a=np.column_stack((np.ones(len(z)),z,z[:,u]*z[:,v]))
        # Fixed per-sample reduction including singletons.
        result.append(np.einsum('ik,kj->ij',a,w/QW,optimize=False))
    return np.vstack(result)
