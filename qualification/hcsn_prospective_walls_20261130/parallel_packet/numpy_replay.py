"""Independently fit supervised wall senders and all direct heads using SciPy/NumPy."""
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import eigh, solve

BASE=Path(__file__).parent
GAIN=.2935240822179327
LO=np.log1p(-GAIN)
SPAN=np.log1p(GAIN)-LO

def supervised(x, labels, width):
    n,t,d=x.shape
    between=np.zeros((d,d)); within=np.zeros_like(between)
    for c in np.unique(labels):
        sub=x[labels==c]; mean=sub.mean(0); delta=mean-x.mean(0)
        noise=(sub-mean).reshape(-1,d)
        within+=noise.T@noise/(n*t); between+=len(sub)*(delta.T@delta)/(n*t)
    _,directions=eigh(between,within+.1*np.eye(d))
    directions=directions[:,::-1]
    dirs=directions[:,np.arange(width)%d].copy()
    orient=np.sign(dirs[np.abs(dirs).argmax(0),np.arange(width)])
    dirs*=orient
    z=x@dirs; gain=1.5/z.std(axis=(0,1)).clip(1e-7)
    bias=[]
    for j in range(width):
        m=1+(width-1-j%d)//d
        bias.append(-gain[j]*np.quantile(z[:,:,j],(j//d+1)/(m+1)))
    return dirs*gain,bias


def probability(x, dirs, bias):
    u=x@dirs + bias
    n,t,j=u.shape
    qs=[];state=np.zeros((n,j))
    for i in range(t):
        state=np.log1p(GAIN*np.tanh(u[:,i,:]+.5*state));qs.append((state-LO)/SPAN)
    q=np.stack(qs,-1)
    powers=(np.arange(64)[:,None] >> np.arange(6)) & 1
    return np.prod(np.where(powers,q[:,:,None,:],1-q[:,:,None,:]),axis=-1)


def moments(p,f):
    n,j,_=p.shape; d=f.shape[1]
    mean=np.einsum('njz,zd->njd',p,f)
    aug=np.c_[np.ones(n),mean.reshape(n,-1)]
    gram=aug.T@aug/n
    for i in range(j):
        block=slice(1+i*d,1+(i+1)*d)
        gram[block,block]=(f.T*p[:,i,:].mean(0))@f
    return aug,gram


def evaluate(data,f,j):
    x=np.array(data['train']['x']);y=np.array(data['train']['y']);xt=np.array(data['test']['x']);truth=np.array(data['test']['y'])
    k=len(data['classes']);dirs,bias=supervised(x,y,j)
    yhot=np.eye(k)[y];mu,g=moments(probability(x,dirs,bias),f)
    reg=np.eye(len(g))*.001;reg[0,0]=0
    h=solve(g+reg,mu.T@yhot/len(x),assume_a='pos')
    train=1-2*((mu@h)*yhot).sum()/len(y)+np.sum(h*(g@h))
    held_p=probability(xt,dirs,bias)
    mu2,g2=moments(held_p,f)
    test=1-2*((mu2@h)*np.eye(k)[truth]).sum()/len(xt)+np.sum(h*(g2@h))
    return float(train),float(test)


if __name__=='__main__':
    source=json.loads(Path(sys.argv[1]).read_text())
    rows=json.loads((BASE/'results.json').read_text())['rows']+json.loads((BASE/'transfer_results.json').read_text())['rows']
    deltas=[]
    for row in rows:
        tr,he=evaluate(source['corpora'][row['corpus']],np.array(source['features'][row['arm']]),row['width'])
        ref=row['direct']; deltas.append(dict(corpus=row['corpus'],arm=row['arm'],width=row['width'],train=abs(tr-ref['train_risk']),held=abs(he-ref['risk'])))
    worst=max(max(r['train'],r['held']) for r in deltas)
    print(json.dumps(dict(max_error=worst,comparisons=len(rows)*2,rows=deltas),indent=2))
    if worst>1e-8: raise SystemExit('independent direct training mismatch')
