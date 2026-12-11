"""Rebuild direct image classifications without torch, using augmented least squares."""
import sys,hashlib,json,time
from pathlib import Path
import numpy as np
from sklearn.datasets import load_digits
from scipy.linalg import lstsq
from scipy.special import expit
from threadpoolctl import threadpool_limits
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base.parent))
from dual_contact import check as ref
arms=('RBF','Sigmoid','CountGate','CountExact','SmoothGate','SmoothExact','LastSmooth')
def sha(x):return hashlib.sha256(x).hexdigest()
def fitbank(x,y,seed):
    rng=np.random.default_rng(seed)
    centers=[]
    for j in range(10):
        a=x[y==j]
        b=a[rng.choice(len(a),5,replace=False)]
        for _ in range(8):
            # Exact same low-to-high coordinate reduction as the reference CPU cdist.
            s=np.zeros((len(a),len(b)))
            for u,v in zip(a.T,b.T):s+=(u[:,None]-v[None,:])**2
            k=s.argmin(1)
            for c in range(5):
                q=a[k==c]
                if len(q):b[c]=q.mean(0)
        centers.extend(b)
    return np.array(centers)
def basis(x,p,tab):
    d=np.zeros((len(x),50))
    states=[np.zeros_like(d) for _ in range(2)]
    elig=[1.,1.]
    ready=[0.,0.]
    locked=[0.,0.]
    for i in range(8):
        dx=x[:,None,8*i:8*i+8]-p[None,:,8*i:8*i+8]
        d+=(dx**2).sum(2)
        dist=d/(8*(i+1))
        j=dist*4096.
        k=np.minimum(j.astype(int),16383)
        for l,t in enumerate(tab):
            y,f=(t[k]*(1-(j-k))[:,:,None]+t[k+1]*(j-k)[:,:,None]).transpose(2,0,1)
            fire=elig[l]*f
            states[l]=(1-fire)*states[l]+fire*y
            ready[l],locked[l]=ready[l]*(1-f)+locked[l],fire*y
            elig[l]=1-fire
    return (np.exp(-1.5*dist),np.tanh(1-3*dist),states[0],ready[0]+locked[0],states[1],ready[1]+locked[1],y)
def main(out):
    ref.setup()
    a=2-6*np.linspace(0,4,16385)
    tabs=[np.stack(ref.pair(m,a,.03+.1*expit(-a),.25,.25),axis=1) for m in ['Flow','Smooth']]
    x,y=load_digits(return_X_y=True)
    source=sha(x.astype('u1').tobytes()+y.astype('u1').tobytes())
    x=x/8.-1.
    cases=[]
    for seed in (271,577,911):
        for idx in np.array_split(np.arange(len(y)),5):
            fit=np.ones(len(y),bool)
            fit[idx]=False
            p=fitbank(x[fit],y[fit],seed)
            target=2*np.eye(10)[y[fit]]-1.
            avg=target.mean(0)
            m={}
            for arm,z in zip(arms,basis(x,p,tabs)):
                h=(z-z[fit].mean(0))/z[fit].std(0)
                U=np.vstack([h[fit],np.sqrt(.001*fit.sum())*np.eye(50)])
                b=np.vstack([target-avg,np.zeros((50,10))])
                w=lstsq(U,b,lapack_driver='gelsd')[0]
                scores=h[idx]@w+avg
                pred=scores.argmax(1)
                m[arm]=[int(np.sum(pred==y[idx])),sha(pred.astype('u1').tobytes())]
            cases.append(dict(seed=seed,start=int(idx[0]),n=len(idx),center_sha=sha(p.tobytes()),models=m))
    with out.open('x') as w:json.dump(dict(folds=cases,input_sha=source,root_residual=ref.peak),w,indent=2)
if __name__=='__main__':
    with threadpool_limits(1):main(Path(sys.argv[1]))
