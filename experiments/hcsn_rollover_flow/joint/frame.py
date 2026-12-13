"""Actor-split AV probes. All channel transforms are estimated on fit actors."""
import hashlib
from pathlib import Path
import numpy as np
from scipy.linalg import solve
from flow.kernel import flow

DATA_SHA = '34ae92f242d65289ad5c8b2ed0e3f06b880a4b77f648cbc004e2a6a9d083f176'
MODES = ('hx','poly','leak','none','no_call','no_risk')
PREFIX = 767


def data(root):
    raw=(Path(root)/'model'/'clips.u8').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==DATA_SHA
    z=np.frombuffer(raw,np.uint8).reshape(-1,243)
    a=z[:,0].astype(int)
    assert np.array_equal(np.unique(a[:PREFIX]),np.arange(64))
    assert np.array_equal(np.unique(a[PREFIX:]),np.arange(64,91))
    return z[:,3:].astype(float).reshape(-1,12,20),np.eye(4)[z[:,2]]-.25,a


def moments(x):
    q=np.quantile(x,[.1,.9],axis=1)
    return np.column_stack((x.std(1),q[0],q[1]))


def split(z):
    return z-z.mean(1,keepdims=True),np.diff(z,axis=1)


def shape(z):
    u,d=split(z)
    return np.column_stack((moments(u),moments(d),d.mean(1)))


def acoustic(z):
    # Dynamics of log-band co-movement. No raw speaker ID.
    def cov(x):
        m=x.transpose(0,2,1)@x/x.shape[1]
        v=m[:,*np.triu_indices(x.shape[-1])]
        return np.sign(v)*np.log1p(np.abs(v))
    u,d=split(z)
    return np.column_stack((z.mean(1),z.std(1),d.std(1),cov(u),cov(d)))


def normalize(x,n):
    z=x[:n]
    axes=tuple(range(x.ndim-1))
    return np.clip((x-z.mean(axes))/np.maximum(z.std(axes),1e-7),-4.,4.)


def frames(z,n):
    u,d=split(z)
    return np.concatenate((normalize(u,n),np.pad(normalize(d,n),((0,0),(1,0),(0,0)))),axis=2)


def channel(x,mode):
    u=.25*np.concatenate((x,-x),axis=2)
    return u if mode=='none' else flow(u,mode,1.5)[0]


def summary(x):
    return np.column_stack((x.mean(1),moments(x),np.diff(x,axis=1).std(1)))


def cross(x,y):
    u=x-x.mean(1,keepdims=True)
    v=y-y.mean(1,keepdims=True)
    m=u.transpose(0,2,1)@v/u.shape[1]
    return m.reshape(len(x),-1)


def kernel(x,n):
    z=normalize(x,n)
    k=z@z[:n].T/z.shape[1]
    d=np.mean(z*z,1)
    d2=np.maximum(d[:,None]+d[:n]-2*k,0.)
    return .5*(np.exp(-d2/3.)+np.exp(-d2))


def krr(k,y,pen):
    n=len(y)
    mean=y.mean(0)
    return mean+k[n:]@solve(k[:n]+pen*np.eye(n),y-mean,assume_a='pos')


def make_views(x,y):
    """Inputs include train then evaluation. Only training targets may be passed."""
    n=len(y)
    a,v=x[:,:,:10],x[:,:,10:]
    A=.5*(kernel(shape(a),n)+kernel(acoustic(a),n))
    V=kernel(shape(v),n)
    out={}
    def predict(mode,pa,pv,ps=None):
        for name,k,pen in [('a',pa,.5),('v',pv,1.),('sum',pa+.5*pv,.5),('tensor',pa*pv,.5)]:
            out[mode,name]=krr(k,y,pen)
        if ps is not None:
            for j,ks in ps.items():
                out[mode,j]=krr(ks,y,2.)
    predict('stats',A,V)
    audio=frames(a,n)
    video=frames(v,n)
    for mode in MODES:
        u,w=channel(audio,mode),channel(video,mode)
        ka,kv=kernel(summary(u),n),kernel(summary(w),n)
        sync={f'gap{j}':kernel(cross(u,np.roll(w,j,axis=1)),n) for j in (0,3,6,9)}
        predict(mode,ka,kv,sync)
    assert all(np.isfinite(t).all() and t.shape==(len(x)-n,4) for t in out.values())
    return out
