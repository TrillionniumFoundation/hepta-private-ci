"""Fit a correction to the score-space gradient. No task labels in feature transforms."""
from dataclasses import dataclass
from itertools import product
import numpy as np

from massive_cell import respond
from massive_guard import gate,support
from massive_panel import require

KINDS=("linear","quadratic","radial2","radial8")
LAM=(.0625,.25,1.,4.)
GAMMA=(1,16)
BETA=(.25,.5,1.,2.,4.)


def normalize(x):
    require(x.ndim==2 and x.shape[1]==64 and np.isfinite(x).all() and np.all(x[:,63]==1),"data")
    length=np.linalg.norm(x[:,:63],axis=1,keepdims=True)
    require((length>0).all(),"norm")
    return x[:,:63]/length


def kernel(a,b,kind):
    t=a@b.T
    if kind=="linear":
        return t
    if kind=="quadratic":
        return .5*(t+t*t)
    require(kind in KINDS[2:],"kernel")
    return np.exp((2 if kind=="radial2" else 8)*(t-1))


def residual(x,y,p,gamma):
    require(p.shape==(64,60) and np.isfinite(p).all() and gamma in GAMMA and
            y.shape==(len(x),) and np.issubdtype(y.dtype,np.integer) and
            ((0<=y)&(y<60)).all(),"targets")
    z=gamma*(x@p)
    a=np.exp(z-z.max(axis=1,keepdims=True))
    return np.eye(60)[y]-a/a.sum(axis=1,keepdims=True)


@dataclass(frozen=True)
class Head:
    u:np.ndarray
    alpha:np.ndarray
    p:np.ndarray
    kind:str

    def scores(self,x):
        return x@self.p+kernel(normalize(x),self.u,self.kind)@self.alpha


def fit(x,y,p,parameters):
    k,lam,gamma,beta=parameters
    require(lam in LAM and beta in BETA,"settings")
    u=normalize(x)
    target=residual(x,y,p,gamma)
    alpha=np.linalg.solve(kernel(u,u,k)+lam*np.eye(len(y)),target)
    return Head(u,beta*alpha,p,k)


def select(z,y,p,x,target,owner):
    u=normalize(z)
    v=normalize(x)
    live=support(y)
    start=x@p
    old=respond(start,owner)
    rows=[]
    for k,l,g in product(KINDS,LAM,GAMMA):
        rhs=residual(z,y,p,g)
        add=kernel(v,u,k)@np.linalg.solve(kernel(u,u,k)+l*np.eye(len(y)),rhs)
        for b in BETA:
            after=gate(old,respond(start+b*add,owner),live)
            hits=(after==target).reshape(-1,4).sum(axis=0)
            rows.append(dict(params=[k,l,g,b],languages=hits.tolist(),
                             total=int(hits.sum()),minimum=int(hits.min())))
    def order(row):
        k,l,g,b=row["params"]
        return -row["total"],-row["minimum"],KINDS.index(k),-l,g,b
    return dict(full=min(rows,key=order),linear=min(rows[:len(LAM)*len(GAMMA)*len(BETA)],key=order),
                grid=rows)


class Blocks:
    """One coordinator over public rows. Block insertion and exact complement downdate."""
    def __init__(self,x,p,settings):
        self.u=normalize(x)
        self.x=x.copy()
        self.p=p.copy()
        self.kind,self.lam,self.gamma,self.beta=settings
        require(self.kind in KINDS and self.lam in LAM and self.gamma in GAMMA and
                self.beta in BETA,"settings")
        self.ids=np.empty(0,dtype=np.int64)
        self.labels=np.empty(0,dtype=np.int64)
        self.inv=np.empty((0,0))

    def check_ids(self,j):
        require(j.ndim==1 and np.issubdtype(j.dtype,np.integer) and len(np.unique(j))==len(j)
                and ((0<=j)&(j<len(self.x))).all(),"indices")

    def append(self,j,y):
        self.check_ids(j)
        require(not np.isin(j,self.ids).any(),"duplicate")
        residual(self.x[j],y,self.p,self.gamma)
        if len(j)==0:
            return
        u=self.u[j]
        b=kernel(self.u[self.ids],u,self.kind)
        c=kernel(u,u,self.kind)+self.lam*np.eye(len(u))
        w=self.inv@b
        q=np.linalg.solve(c-b.T@w,np.eye(len(j)))
        right=-w@q
        proposed=np.block([[self.inv-right@w.T,right],[right.T,q]])
        require(np.isfinite(proposed).all(),"nonfinite append")
        self.inv=(proposed+proposed.T)*.5
        self.ids=np.concatenate((self.ids,j.astype(np.int64)))
        self.labels=np.concatenate((self.labels,y.astype(np.int64)))

    def remove(self,j):
        self.check_ids(j)
        stale=np.isin(self.ids,j)
        require(stale.sum()==len(j),"absent")
        if not len(j):
            return
        a=self.inv[np.ix_(~stale,~stale)]
        b=self.inv[np.ix_(~stale,stale)]
        d=self.inv[np.ix_(stale,stale)]
        proposed=a-b@np.linalg.solve(d,b.T)
        require(np.isfinite(proposed).all(),"nonfinite removal")
        self.inv=(proposed+proposed.T)*.5
        self.ids=self.ids[~stale]
        self.labels=self.labels[~stale]

    def head(self):
        x=self.x[self.ids]
        y=residual(x,self.labels,self.p,self.gamma)
        return Head(self.u[self.ids],self.beta*(self.inv@y),self.p,self.kind)

    def validate(self):
        u=self.u[self.ids]
        eye=np.eye(len(u))
        err=float(np.max(abs((kernel(u,u,self.kind)+self.lam*eye)@self.inv-eye),initial=0))
        require(err<1e-8,"inverse")
        return err
