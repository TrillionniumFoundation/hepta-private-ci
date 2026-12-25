"""Reconstructed independent R17 arithmetic shared by R22, R23 and R25."""
import os,sys,json
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
from hashlib import sha256
import numpy as np
from scipy.linalg import lstsq
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_info
INPUT='87ff0c9e40dc7e2c0e34e7257799c2e3f3aec1a016363bb11cad869ec428a826'
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
STUDY=BASE.parent/'optical_study'
TOL=1.e-8
GROUPS={179:(811,1481,3371),71:(229,1289,2179)}
SEEDS=GROUPS[179]
def split(shift):return np.array_split(np.roll(np.arange(1797),shift),5)
SPLITS=split(179)
sha=lambda b:sha256(b).hexdigest()
digest=lambda x:sha(x.tobytes())
peak=lambda x:float(np.max(abs(x)))
checksum=lambda p:sha(p.read_bytes())
read=lambda p:json.loads(p.read_bytes())
def write(p,z,verbose=False):
    p.write_text(json.dumps(z,indent=2 if verbose else None,separators=None if verbose else (',',':'),
                            allow_nan=False,default=lambda x:x.item())+'\n')
ORIGINAL={
'paired':('9ca9641b7cf5ffcf655280a8bc7895a35d68f0c7126932332e2ed8dcd1861feb','d397afc63e6e37a9396cdafb0f237b5d5dc3ed34ed4841900f93bc5c86a211d5'),
'cache':('ba8f2488ea1b3b067f21ad40a95500ab953aec5886887e4f545120b3d0ea7b33','475b79e5a9fb4ab501bad1f9368ca7804dfebfd23935fb92824424e6ce54717a'),
'schedule':('c8e1f73bc80617d6b4aa4d8a5f7d0bf8a4f2ff2ef6b2f95508e0a3ef54f0f67e','f1834bb509baa2628683388dddfb194db461734eea1130dd213aad0bdb89022c')}
def datasets():
    os.sched_setaffinity(0,{2})
    assert all(r['num_threads']==1 for r in threadpool_info())
    X,Y=load_digits(return_X_y=True)
    assert sha(X.astype('u1').tobytes()+Y.astype('u1').tobytes())==INPUT
    return X/8.-1.,Y
def persist(folder,out,**arrays):
    old=folder/'HELD.npz'
    expected=ORIGINAL[folder.name]
    assert checksum(old)==expected[0]
    stored=np.load(old,allow_pickle=False)
    assert set(stored.files)==set(arrays)
    for k,a in arrays.items():assert np.array_equal(a,stored[k])
    trial=folder/'REPLAY.npz'
    np.savez_compressed(trial,**arrays)
    out['held_sha']=checksum(trial)
    assert out['held_sha']==expected[0]
    write(folder/'CPU.json',out)
    print('NPZ',expected[0],'CPU',checksum(folder/'CPU.json'),'byte_matches',checksum(folder/'CPU.json')==expected[1])

def centers(x,y,seed):
    r=np.random.default_rng(seed)
    result=[]
    for c in range(10):
        rows=x[y==c]
        p=rows[r.choice(len(rows),5,replace=False)]
        for _ in range(8):
            labels=np.add.accumulate((rows[:,None]-p)**2,axis=2)[:,:,-1].argmin(axis=1)
            for k in range(5):
                selected=rows[labels==k]
                if len(selected):p[k]=np.add.accumulate(selected,axis=0)[-1]/len(selected)
        result.append(p)
    return np.vstack(result)
def radial(x,p):
    d=np.einsum('ij,ij->i',x,x)[:,None]+np.einsum('ij,ij->i',p,p)-2*x@p.T
    return np.exp(-d/16.)
def normalize(h):
    m=np.mean(h,axis=0)
    diff=h-m
    s=np.sqrt(np.mean(diff*diff,axis=0))
    assert min(s)>1e-13
    return diff/s,m,s
def optimal(z,t):
    A=np.vstack([z,np.sqrt(.001*len(z))*np.eye(z.shape[1])])
    b=np.vstack([t,np.zeros((z.shape[1],t.shape[1]))])
    w,_,rank,_=lstsq(A,b,lapack_driver='gelsy')
    assert rank==z.shape[1]
    return w
def objective(z,w,t):
    return float(np.sum((z@w-t)**2)/len(z)+.001*np.sum(w*w))
def evaluate(x,t,p,w=None):
    h=radial(x,p)
    z,m,s=normalize(h)
    if w is None:w=optimal(z,t)
    return (objective(z,w,t),p,h,z,m,s,w)
def gradients(x,p,h,z,s,w,t,chain=1.):
    q=2./len(x)*(z@w-t)
    dw=z.T@q+.002*w
    A=q@w.T
    g=(A-A.mean(axis=0)-z*(A*z).mean(axis=0))/s
    d=g*h*chain
    dp=(d.T@x-d.sum(axis=0)[:,None]*p)/8
    return dp,dw
class Adam:
    def __init__(self,param,lr):
        self.lr=lr; self.m=np.zeros_like(param); self.v=np.zeros_like(param)
    def move(self,param,g,t):
        self.m=.9*self.m+.1*g
        self.v=.999*self.v+.001*g*g
        mhat=self.m/(1-.9**t)
        vhat=self.v/(1-.999**t)
        param-=self.lr*mhat/(np.sqrt(vhat)+1.e-8)
