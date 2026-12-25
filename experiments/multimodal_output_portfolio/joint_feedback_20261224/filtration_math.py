"""Bounds for any common mixture, with endogenous splitting of a date-three information cell."""
import numpy as np
from scipy.sparse import csr_matrix
from tree_policy import utility as U,inverse as V,BASE,CENTER,WIDTH,require


def first(g):
    ids,ix=np.unique(g,return_index=True)
    require(np.array_equal(ids,np.arange(len(ix))),"history")
    return ix


def slope(x,b,p):
    z=x-CENTER
    s=z/np.hypot(z,WIDTH)
    return (1.-p*s)/(1.-b*s)


def link(lo,hi,b,p):
    x=slope(lo,b,p)
    y=slope(hi,b,p)
    return np.minimum(x,y),np.maximum(x,y)


def step(q,t):
    return np.minimum(q[0][:,None]*t,q[1][:,None]*t)


def pool(ix,n):
    return csr_matrix((np.ones(len(ix)),(ix,np.arange(len(ix)))),shape=(n,len(ix)))


class Cells:
    def __init__(self,h,g):
        self.h=h
        self.ix=first(h)
        self.n=len(self.ix)
        self.I=int(max(g))+1
        self.key=h*self.I+g
        self.count=np.bincount(g)
        self.raw=self.sum(np.ones(len(g)))
        self.w=self.raw/self.count
        self.used=self.w>0.
        require(self.count.min()>0 and (self.used.sum(1)>0).all(),"positive")

    def sum(self,x):
        return np.bincount(self.key,weights=x,minlength=self.n*self.I).reshape(self.n,self.I)

    def mean(self,x):
        return self.sum(x)/np.maximum(self.raw,1.)

    def reduce(self,x):
        return np.where(self.used,x,np.inf).min(1),np.where(self.used,x,-np.inf).max(1)

    def transfer(self,child):
        ix=self.h[child.ix]
        require(np.array_equal(ix[child.h],self.h),"filtration")
        return pool(ix,self.n)


class Geometry:
    def __init__(self,s,g):
        self.s=s
        self.G=[Cells(h,g)for h in s.g]
        self.F=Cells(s.r[3],g)
        self.b=.15+.6*s.bit
        self.r=[self.b[c.ix,t]for t,c in enumerate(self.G)]
        for t,c in enumerate(self.G):
            require(np.array_equal(self.b[:,t],self.r[t][c.h]),"coarse utility")
        self.parent=self.G[3].h[self.F.ix]
        self.compress=self.G[3].transfer(self.F)
        self.up=[self.G[t].transfer(self.G[t+1])for t in range(3)]
        require(np.array_equal(s.r[2][self.F.ix][self.F.h],s.r[2]),"mask")


def terminal(geo,X,ref):
    # X[k] is the realized leaf in date-three utility units. X[0] declines.
    # The fine grouping for X[0] is used only to bound effects of revelation.
    g,f=geo.G[3],geo.F
    c=geo.parent
    b=geo.r[3]
    p=geo.b[g.ix,2]
    xs=[f.mean(x)for x in X]
    allv=np.stack([V(z,b[c,None])for z in xs])
    lo,hi=f.reduce(allv.min(0))[0],f.reduce(allv.max(0))[1]
    links=link(lo,hi,b[c],p[c])
    base=g.mean(X[0])
    at=(g.w*base).sum(1)/g.w.sum(1)
    root=V(at,b)
    tangent=U(root,p)[:,None]+slope(root,b,p)[:,None]*(base-at[:,None])
    ans=[]
    sides=[]
    for k in range(3):
        z=f.w*(xs[k]-xs[ref])
        move=geo.compress@step(links,z)
        if k==ref:
            ans.append(np.zeros_like(move))
            continue
        if k==0 or ref==0:
            # F=u_parent o u_child^{-1}. For adverse refinement use the
            # supporting tangent of the coarse side and Jensen on the fine side.
            paid=max(k,ref)
            sign=1 if ref==0 else -1
            bad=sign*(b-p)<0
            cost=geo.compress@(f.w*U(allv[paid],p[c,None]))
            line=sign*(cost-g.w*tangent)
            move=np.where(bad[:,None],line,move)
            sides.append([int(bad.sum()),int((sign*(b-p)>0).sum()),int((b==p).sum())])
        ans.append(move)
    ranges=[g.reduce(V(base,b[:,None]))]+[f.reduce(x)for x in allv[1:]]
    return ans,ranges,sides


def prices(geo,y,mask,fee,ref):
    s,G,b=geo.s,geo.G,geo.b
    c=G[2]
    send=mask[s.r[2]]
    require(y.shape==(2,len(b),4) and ref in (0,1),"arms")
    def select(t):
        a=y[0,:,t]
        z=y[1,:,t]
        return [U(x,b[:,t])for x in (a,z-fee,np.where(send,z,a)-fee)]
    today=select(2)
    future=select(3)
    tail,limits,sides=terminal(geo,future,ref)
    values=[]
    lo=np.full(c.n,np.inf)
    hi=-lo
    for k in range(3):
        # Keep the mass unnormalised. Both the reached date-two and
        # date-three rewards carry a quarter at the root.
        move=c.sum(today[k]-today[ref])/c.count
        values.append((move+geo.up[2]@tail[k])/4.)
        last=geo.F if k else G[3]
        for hi_side,v in enumerate(limits[k]):
            level=c.mean((today[k]+U(v[last.h],b[:,2]))*.5)
            lower,upper=c.reduce(V(level,geo.r[2][:,None]))
            if hi_side:
                hi=np.maximum(hi,upper)
            else:
                lo=np.minimum(lo,lower)
    links=[None]*3
    for t in (2,1,0):
        cell=G[t]
        other=b[cell.ix,t-1] if t else BASE
        links[t]=link(lo,hi,geo.r[t],other)
        require(np.all(lo<=hi+1.e-11) and np.all(links[t][0]>0.),"interval")
        if t:
            new=G[t-1]
            def propagate(lim,j):
                curve=b[:,t-1]
                z=new.mean((U(y[0,:,t-1],curve)+(4-t)*U(lim[cell.h],curve))/(5-t))
                return new.reduce(V(z,geo.r[t-1][:,None]))[j]
            lo,hi=propagate(lo,0),propagate(hi,1)
    return np.stack(values,axis=2),links,sides


def lower(geo,row,w):
    x,links,_=row
    z=(x*w[:,None,:]).sum(2)
    for t in (2,1,0):
        z=step(links[t],z)
        if t:
            z=geo.up[t-1]@z
    return z.sum(0)
