"""Support-adapted direct editing on binary coordinates, no inference-time neighbors."""
import os,sys,hashlib,time
from pathlib import Path
for k in ('BLIS_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np
from scipy.linalg import solve_triangular, cho_solve, cho_factor
HERE=Path(__file__).resolve().parent
def archive():
    name='decentralized-cell-learning-r13-20261212'
    for p in (HERE.parents[1]/name,HERE.parent/'r13'):
        if (p/'wsp'/'cases.npz').is_file():return p/'wsp'
    raise FileNotFoundError(name)
sys.path.insert(0,str(archive()))
import dynamic as d
from sklearn.datasets import load_digits

def cases(panel):
    if panel=='agent':
        return d.X.astype(float),d.y.astype(int),list(d.splits(True)),d.owner
    if panel!='digits':raise ValueError(panel)
    ds=load_digits()
    x=(np.delete(ds.data,[0,7,56],axis=1)>=8).astype(float)
    y=ds.target
    dup=np.unique(x,axis=0,return_inverse=True)[1].ravel()
    pieces=np.array_split(np.arange(len(x)),10)
    splits=[]
    for f,te in enumerate(pieces):
        allowed=np.concatenate([part for j,part in enumerate(pieces) if abs(j-f)>1])
        train=allowed[~np.isin(dup[allowed],dup[te])]
        inc=train[y[train]>=8]
        old=train[y[train]<8]
        splits.append((f,[old]+list(np.array_split(inc,5)),te))
    return x,y,splits,np.concatenate([np.full(len(test),f) for f,_,test in splits])

def sha(arr):
    m=hashlib.sha256()
    for x in arr:m.update(np.ascontiguousarray(x).tobytes())
    return m.hexdigest()

def solve(G,rhs):return cho_solve(cho_factor(G,check_finite=False),rhs,check_finite=False)

def read(x,y,lam=16.):
    return solve(x.T@x+lam*np.eye(x.shape[1]),x.T@y)

def inputs(x):
    return np.column_stack((x,np.ones(len(x))))

def transform(u,a):return np.column_stack([u,np.maximum(u@a,0.)])

def score(u,model):
    if isinstance(model,list):
        x,t=model
        best=distance(keys(u),x).argmin(1)
        return t[best]
    a,b=model
    return transform(u,a)@b

def direct(u,y,width=48):
    """R15 signed projections under single-bit gates. Recompute from rows."""
    G=u.T@u+16*np.eye(62)
    coeff=solve(G,u.T@y)
    r=y-u@coeff
    pool=[]
    for i in range(61):
        ids=np.delete(np.arange(61),i)
        idx=u[:,i]>0
        if not idx.any():continue
        ux=u[idx]
        v=ux[:,ids]
        cross=ux.T@v
        T=v.T@v-cross.T@solve(G,cross)+16*np.eye(60)
        R=v.T@r[idx]
        L=np.linalg.cholesky(T)
        Z=solve_triangular(L,R,lower=True,check_finite=False)
        h,s,_=np.linalg.svd(Z,full_matrices=False)
        Q=solve_triangular(L.T,h,lower=False,check_finite=False)
        Q/=np.linalg.norm(Q,axis=0)
        for j in np.flatnonzero(s*s>1e-9):
            pool.append((float(s[j]**2),i,np.insert(Q[:,j]*2,i,0.)))
    pool.sort(key=lambda z:-z[0])
    a=np.zeros((62,width))
    hidden=np.zeros((len(u),width))
    for j,(_,i,z) in enumerate(pool[:width]):
        hidden[:,j]=(u[:,:61]@z)*u[:,i]
    b=read(np.column_stack((u,hidden)),y)
    for j,(_,i,z) in enumerate(pool[:width]):
        hi=z.clip(min=0).sum()
        lo=z.clip(max=0).sum()
        a[:61,j]=z
        a[i,j]=hi-lo
        a[61,j]=-hi
        b[i]+=lo*b[62+j]
    return a,b

def bp(u,y,width,n,seed=13):
    """Same CE, minibatches and step schedule as R15 refit/hybrid.py, from scratch."""
    rng=np.random.default_rng(seed)
    a=rng.normal(size=(62,width))*np.sqrt(2/62)
    b=rng.normal(size=(62+width,y.shape[1]))/np.sqrt(62+width)
    rng=np.random.default_rng(seed)
    z=[a,b]
    m=[np.zeros_like(w) for w in z]
    v=[np.zeros_like(w) for w in z]
    step=0
    for e in range(n):
        ids=rng.permutation(len(u))
        for j in range(0,len(ids),512):
            ix=ids[j:j+512]
            x=u[ix]
            h=transform(x,a)
            logits=h@b
            pred=np.exp(logits-logits.max(1,keepdims=True))
            pred/=pred.sum(1,keepdims=True)
            err=(pred-y[ix])/len(ix)
            grad=[x.T@((err@b[62:].T)*(h[:,62:]>0)), h.T@err+b/len(u)]
            step+=1
            rate=.004*(1-.85*e/max(n-1,1))*np.sqrt(1-.999**step)/(1-.9**step)
            for k,g in enumerate(grad):
                m[k]=.9*m[k]+.1*g
                v[k]=.999*v[k]+.001*g*g
                z[k]-=rate*m[k]/(np.sqrt(v[k])+1.e-8)
    return a,b

BITS=np.left_shift(np.uint64(1),np.arange(61,dtype='u8'))
ALL=np.uint64(2**61-1)
def keys(x):
    return np.ascontiguousarray(x[:,:61],dtype='u8')@BITS

def distance(a,b):return np.bitwise_count(np.bitwise_xor.outer(a,b))

def masks():
    rng=np.random.default_rng(1765)
    return [ALL]+[BITS[rng.choice(61,20,replace=False)].sum() for _ in range(6)]

def candidates(old,new,mode):
    centers=keys(new)
    protected=np.unique(keys(old))
    cols=[]
    for mask in (masks() if mode=='multi' else [ALL]):
        c=np.unique(centers&mask)
        z=np.unique(protected&mask)
        r=distance(c,z).min(1)
        if mode=='point':r=np.minimum(1,r)
        k=r>0
        c,r=c[k],r[k].astype(float)
        p=((c[:,None]&BITS)>0).astype(float)
        w=2*p-((BITS&mask)>0)
        a=np.column_stack((w,r-p.sum(1)))
        cols.append(a)
    return np.vstack(cols).T.copy()

def grow(old,new,y,base,mode,width=48):
    a,b=base
    C=candidates(old,new,mode)
    if not C.size:return a.copy(),b.copy()
    H=np.maximum(new@C,0)
    err=y-score(new,base)
    if mode=='point':
        # Empirical class frequencies. Each cell has a disjoint singleton support.
        delta=(H.T@err)/H.sum(0)[:,None]
        return np.column_stack((a,C)),np.vstack((b,delta))
    return select(a,b,C,H,err,width)

def select(a,b,C,H,err,width):
    # Remove training-identical features to prevent rescaling the ridge penalty by copying.
    _,idx=np.unique((H.astype('u1') if np.array_equal(np.rint(H),H) and H.max()<=255 else H).T,axis=0,return_index=True)
    idx.sort()
    H=H[:,idx].copy()
    C=C[:,idx]
    diag=(H*H).sum(0)+1
    R=H.T@err
    prior=np.empty((width,H.shape[1]))
    picks=[]
    gain=0.
    for j in range(min(width,H.shape[1])):
        val=(R*R).sum(1)/diag
        val[picks]=-1
        k=int(val.argmax())
        if val[k]<1e-10:break
        gain+=val[k]
        w=H[:,k]@H-prior[:j,k]@prior[:j]
        assert diag[k]>=1.-1e-8 and abs(diag[k]-1-w[k])<1e-6
        w[k]=diag[k]
        prior[j]=w/np.sqrt(diag[k])
        R-=np.outer(w/diag[k],R[k])
        diag-=prior[j]**2
        diag[k]=1.
        picks.append(k)
    Hv=H[:,picks]
    delta=read(Hv,err,1.)
    residual=err-Hv@delta
    assert abs((err*err).sum()-(residual*residual).sum()-(delta*delta).sum()-gain)<1e-6
    return np.column_stack((a,C[:,picks])),np.vstack((b,delta))

Q=1<<24
def integer_scores(u,model):
    a,b=(np.rint(z*Q).astype('i8') for z in model)
    assert max(int(np.abs(z).max()) for z in (a,b))<2**31
    x=u.astype('i8')
    h=np.column_stack((x*Q,np.maximum(x@a,0)))
    assert int(np.abs(h).max())*int(np.abs(b).sum(0).max())<2**63
    return h@b

def fit(name,base,old,new,u,targets,epochs):
    all_rows=np.concatenate((old,new))
    if name=='frozen':return base
    if name=='linear':
        return np.zeros((62,0)),read(u[all_rows],targets[all_rows])
    if name=='refit':
        return base[0],read(transform(u[all_rows],base[0]),targets[all_rows])
    if name=='NN':
        return [keys(u[all_rows]),targets[all_rows]]
    if name.startswith('bp'):return bp(u[all_rows],targets[all_rows],int(name[2:]),epochs)
    if name.startswith('direct'):return direct(u[all_rows],targets[all_rows],int(name[6:]))
    return grow(u[old],u[new],targets[new],base,name)
