"""Sums of auto- and cross-products only, with independent ridge solutions."""
import numpy as np
from features import simple
from waveform import need,pin


def transforms(f):
    # Rows indexed by utterance and the three fixed band positions, no speaker normalization.
    n=len(f['old'])
    r=f['acoustic'].reshape(-1,8,16)
    lag=np.concatenate([np.zeros_like(r[:,:1]),r[:,:-1]],axis=1)
    proxy=simple(np.concatenate((r,lag,r-lag),axis=2).reshape(-1,384)).reshape(n,3,384)
    direct=f['acoustic']
    linear=f['mel']
    recurrent=f['signed']
    one=np.ones((n,3,1))
    def join(*blocks):return np.concatenate([one,*blocks],axis=2).astype('<f4').astype('f8')
    prior=np.repeat(f['prior'][:,None,:],3,axis=1)
    return {'direct':join(direct),'plain':join(direct,linear),'state':join(recurrent,linear),
            'delays':join(proxy,linear),'full':join(recurrent,linear,f['taps'],prior),
            'raw_bank':join(proxy,linear,f['taps'],prior),'bank':join(f['taps'],prior)}


def moments(x,d,spread=True):
    a=x if spread else x[:,1:2]
    t=np.repeat(np.eye(10)[d],a.shape[1],axis=0)
    a=a.reshape(-1,a.shape[-1])
    return a.T@a,a.T@t


def solve(s,reg):
    a,b=s
    raw=np.linalg.solve(a+np.eye(len(a))*reg,b)
    v=np.rint(raw*4096)
    need(np.isfinite(v).all() and abs(v).max()<32768)
    return v.astype('<i2')


def predict(x,w,spread=True):
    q=x if spread else x[:,1:2]
    # Explicit summation keeps singleton and batch paths bit-identical in the score layer.
    result=np.zeros((*q.shape[:2],10))
    for j in range(q.shape[2]):
        result+=q[:,:,j:j+1]*(w[j]/4096.)
    return result.mean(1)


def summary(p,y):
    return [int((p==y).sum()),int(((p!=y)&(p>=0)).sum()),int((p<0).sum())]


def rank(z):
    pos=np.argsort(-z,kind='stable')
    best=pos[:,0]
    top=np.take_along_axis(z,pos[:,:2],axis=1)
    return best,top[:,0],top[:,0]-top[:,1]


def gate(z,low,gap):
    d,s,m=rank(z)
    return np.where((s>=low)&(m>gap),d,-1)
