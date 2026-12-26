"""Small exact readout editors for missing-modality updates. CPU, float64."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from scipy.linalg import eigh,cho_factor,cho_solve
from joint.frame import frames,channel,summary,kernel,data


R=32
BUDGET=.03
SEEDS=(13,29,47,71,101)
PENS=(.1,.5,2.,8.)
GAINS=tuple(2.**j for j in range(-8,5))
DOMAINS=('av','a','v')
METHODS=('frozen','latest','prox','shared','woodbury','orth','paired_copy','joint','capped','augmented')
TUNED=('latest','prox','shared','orth','joint','augmented')
LINK={'woodbury':'shared','paired_copy':'shared','capped':'joint'}


def solve(a,b):
    return cho_solve(cho_factor(a,check_finite=False),b,check_finite=False)


def embed(base,z,mode='hx'):
    # First n rows alone determine statistics, eigenvectors, and centering.
    n=len(base)
    x=np.concatenate((base,z))
    k=kernel(summary(channel(frames(x,n),mode)),n)
    s,u=eigh(k[:n],subset_by_index=(n-R,n-1))
    assert s.min()>1.e-7
    u*=np.sign(u[abs(u).argmax(axis=0),np.arange(R)])
    f=k@(u/np.sqrt(s))
    return f-f[:n].mean(0)


def prepare(x,y,a,seed,held,mode='hx'):
    # Never materialize the missing branch of a training update.
    groups=np.unique(a[:575])
    assert len(groups)==48 and len(np.unique(a[575:767]))==16
    assert not set(a[:575])&set(a[575:767]) and not set(a[:767])&set(a[767:])
    mix=np.random.default_rng(seed).permutation(groups)
    idx=lambda people: np.flatnonzero(np.isin(a[:575],people))
    base=idx(mix[:24])
    batches=[(j%2,idx(people)) for j,people in enumerate(mix[24:].reshape(8,3))]
    assert np.array_equal(np.sort(np.concatenate([base]+[i for m,i in batches])),np.arange(575))
    n=len(base)
    f0=[];query=[];train={}
    for m in range(2):
        where=slice(10*m,10*m+10)
        visible=[(j,i) for j,(b,i) in enumerate(batches) if b==m]
        obs=np.concatenate([i for j,i in visible])
        z=np.concatenate((x[obs,:,where],x[held,:,where]))
        feat=embed(x[base,:,where],z,mode)
        f0.append(feat[:n])
        query.append(feat[n+len(obs):])
        k=n
        for j,i in visible:
            train[j]=(m,feat[k:k+len(i)],y[i])
            k+=len(i)
        assert k==n+len(obs)
    f0=np.hstack(f0)
    assert np.linalg.matrix_rank(f0)==2*R
    return f0,y[base],[train[j] for j in range(8)],query,y[held],a[held]


def design(m,x,split):
    z=np.zeros((len(x),R*(4 if split else 2)))
    z[:,m*R:(m+1)*R]=x
    if split:
        z[:,(2+m)*R:(3+m)*R]=x
    return z


def trust(a,b,c,w0,radius=BUDGET):
    # Exact KKT solution of the convex constrained block fit.
    c0=np.zeros_like(a)
    c0[:2*R,:2*R]=c
    u=np.zeros_like(b)
    u[:2*R]=w0
    lam,v=eigh(c0,a,check_finite=False)
    assert lam.min()>-1.e-10
    lam=np.maximum(lam,0.)
    e=v.T@(b-a@u)
    g=lam*np.sum(e*e,axis=1)
    energy=lambda t: np.sum(g/(1.+t*lam)**2)
    t=0.
    if energy(0.)>radius**2:
        right=1.
        while energy(right)>radius**2:
            right*=2.
        left=0.
        for _ in range(50):
            mid=(left+right)/2
            if energy(mid)>radius**2:
                left=mid
            else:
                right=mid
        t=right
    w=u+v@(e/(1.+t*lam[:,None]))
    drift=w-u
    assert np.max(abs(a@w-b+t*c0@drift))<1.e-8
    risk=np.sum(drift*(c0@drift))
    assert risk<=radius**2+1.e-11
    if t:
        assert abs(risk-radius**2)<1.e-10
    return w,t


class Editor:
    """Each instance contains all model-specific persistent arrays."""
    def __init__(self,name,x,y,base,pen,gain):
        assert name in METHODS and pen>0 and gain>0
        self.name=name
        self.pen=pen
        self.gain=gain
        self.dual=0.
        if name in ('joint','capped'):
            self.w=np.vstack((base,np.zeros_like(base)))
            self.a=np.diag(np.repeat([pen,pen/gain],2*R))
            self.a[:2*R,:2*R]+=x.T@x
            self.b=np.vstack((x.T@y,np.zeros_like(base)))
            if name=='capped':
                self.c=x.T@x/len(x)
                self.old=base.copy()
        else:
            self.w=base.copy()
        if name in ('shared','paired_copy','augmented'):
            self.a=x.T@x+pen*np.eye(2*R)
            self.b=x.T@y
            if name=='paired_copy':
                self.old=base.copy()
            if name=='augmented':
                # Extra masked copies of the initially available paired rows.
                for m in (0,1):
                    cols=slice(m*R,(m+1)*R)
                    self.a[cols,cols]+=gain*(x[:,cols].T@x[:,cols])
                self.b*=1+gain
        if name=='orth':
            self.old=base.copy()
            self.a=np.stack([np.eye(R)*pen/gain]*2)
            self.b=base.reshape(2,R,-1).copy()*(pen/gain)
        if name=='woodbury':
            self.p=solve(x.T@x+pen*np.eye(2*R),np.eye(2*R))

    def edit(self,m,x,y):
        name=self.name
        if name=='frozen':
            return
        cols=slice(m*R,(m+1)*R)
        scale=self.gain
        if name in ('latest','prox','orth'):
            if name=='orth':
                self.a[m]+=x.T@x
                self.b[m]+=x.T@y
                self.w[cols]=solve(self.a[m],self.b[m])
            else:
                if name=='latest':
                    self.w.fill(0.)
                self.w[cols]+=solve(x.T@x+self.pen/scale*np.eye(R),x.T@(y-x@self.w[cols]))
            return
        z=design(m,x,name in ('joint','capped'))
        if name=='woodbury':
            proj=self.p@z.T
            k=solve(z@proj+np.eye(len(x))/scale,proj.T).T
            self.w+=k@(y-z@self.w)
            self.p-=k@proj.T
            self.p=.5*(self.p+self.p.T)
            return
        if name not in ('shared','paired_copy'):
            scale=1.
        self.a+=scale*(z.T@z)
        self.b+=scale*(z.T@y)
        if name=='capped':
            self.w,self.dual=trust(self.a,self.b,self.c,self.old)
        else:
            self.w=solve(self.a,self.b)

    def weights(self):
        full=self.w[:2*R]
        if self.name in ('joint','capped'):
            mono=full+self.w[2*R:]
        else:
            mono=full
        pair=self.old if self.name in ('orth','paired_copy') else full
        return pair,mono[:R],mono[R:]

    def bytes(self):
        return sum(x.nbytes for x in vars(self).values() if isinstance(x,np.ndarray))

    def predict(self,query):
        pair,a,v=self.weights()
        return np.stack((np.hstack(query)@pair,query[0]@a,query[1]@v))


def initial(x,y,pen):
    return solve(x.T@x+np.eye(x.shape[1])*pen,x.T@y)
