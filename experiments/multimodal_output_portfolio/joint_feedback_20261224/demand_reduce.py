"""Compress empirical conditional means without constructing rectangular zero blocks."""
import numpy as np
import torch

from demand import Tariff,require


class Conditional:
    def __init__(self,group,mass,n):
        order=np.argsort(group,kind="stable")
        count=np.bincount(group,minlength=n)
        require(len(count)==n and min(count)>0 and
                np.max(abs(np.bincount(group,weights=mass)-1.))<1.e-12,"averaging matrix")
        self.a=torch.sparse_csr_tensor(torch.tensor(np.r_[0,count.cumsum()]),
              torch.tensor(order),torch.tensor(mass[order]),size=(n,len(group)),dtype=torch.float64)

    def to(self,y):
        require(y.dtype==self.a.dtype and y.device==self.a.device,"conditional type")
        return self

    def __rmatmul__(self,x):
        s=x.shape
        return torch.sparse.mm(self.a,x.reshape(-1,s[-1]).T).T.reshape(*s[:-1],-1)


class Compressed:
    def __init__(self,code,observed,device,dtype=torch.float32):
        require(device=="cpu","local")
        self.raw=[]
        self.bits=[]
        self.groups=[]
        for t in range(4):
            _,pos,g=np.unique(code[:,:t+1].reshape(len(code),-1),axis=0,
                              return_index=True,return_inverse=True)
            self.raw.append(g)
            self.bits.append(torch.as_tensor(observed[pos,t],dtype=dtype))
            self.groups.append(torch.as_tensor(g,dtype=torch.long))
        self.first=pos
        self.count=[np.bincount(g)for g in self.raw]
        self.width=list(map(len,self.count))
        self.root=torch.tensor(self.count[0]/len(code))
        self.coeff=[.15+.6*x.double()for x in self.bits]
        self.level=torch.stack([x[h]for x,h in zip(self.coeff,self.groups)],1)
        self.reduce=[]
        self.predecessor=[]
        self.prob=[]
        for t,g in enumerate(self.raw):
            self.reduce.append(Conditional(g,1./self.count[t][g],self.width[t]))
            if t<3:
                child=self.raw[t+1]
                loc=np.unique(child,return_index=True)[1]
                par=g[loc]
                require(np.array_equal(par[child],g),"refinement")
                self.predecessor.append(self.level[loc,t])
                self.prob.append(Conditional(par,self.count[t+1]/self.count[t][par],self.width[t]))


def slim(code,inputs,limit):
    f=code["Finer"]
    space=f.__init__.__globals__
    require(space is f.__bases__[0].__init__.__globals__,"same source")
    old=space["Tree"]
    space["Tree"]=Compressed
    try:
        p=f(inputs,slice(0,limit),"cpu")
    finally:
        space["Tree"]=old
    p.tariff=code["Tariff"](p,"cpu")
    return p
