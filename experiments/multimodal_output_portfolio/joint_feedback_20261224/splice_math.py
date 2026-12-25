"""Protect against arbitrary common motion loss, with fixed public observations."""
import numpy as np
from scipy.sparse import csr_matrix,coo_matrix
from scipy.optimize import linprog
from filtration_math import U,BASE,Cells,step,slope,require
from filtration_lp import settle,Q


def late(x,c,b):
    # x has eight arms, same motion. Optimize the loss difference before propagating.
    require(x.shape[0]==8 and np.array_equal(x[...,3],np.broadcast_to(x[0,...,3],x[...,3].shape)),
            "shared motion")
    q=x[...,:3]
    total=q.sum(-1)
    worst=q.max(-1)
    floor=(total[0]-total)/8.+np.minimum(0.,worst[0]-worst)/2.
    base=1.-total[0]/8.-worst[0]/2.-c
    return np.where(floor>=0.,U(base+floor,b)-U(base,b),(1.+b)*floor)


def spread(child,parent):
    l=(1.+parent)/(1.+child)
    h=slope(1.,child,parent)
    return np.minimum(l,h),np.maximum(l,h)


class Guard:
    def __init__(self,s,g):
        self.b=.15+.6*s.bit
        self.last=Cells(s.r[3],g)
        self.now=Cells(s.r[2],g)
        self.up=self.now.transfer(self.last)
        self.v=[]
        for t in range(4):
            ix=(self.last if t==3 else self.now).ix
            self.v.append(spread(self.b[ix,t],self.b[ix,t-1]if t else BASE))
            group=self.last if t==3 else self.now
            require(np.array_equal(self.b[ix,t][group.h],self.b[:,t]),"prefix")

    def gains(self,x,c,fee):
        now,last=self.now,self.last
        a=late(x[:,:,2],c[:,2]+fee,self.b[:,2])
        z=late(x[:,:,3],c[:,3]+fee,self.b[:,3])
        part=[]
        for k in range(8):
            end=step(self.v[3],last.sum(z[k])/last.count)
            diff=now.sum(a[k])/now.count+self.up@end
            for t in (2,1,0):
                diff=step(self.v[t],diff)
            part.append(diff/4.)
        return np.stack(part,2)


def evaluate(x,row):
    return np.einsum("pfia,pfa->i",x,row)/6.


def maximize(x):
    # x includes the three purchased prices. Declined prices are unchanged.
    p,f,i,a=x.shape
    n=p*f
    m=n*a
    require(p==3 and a==8 and (x[:,:,:,0]==0.).all(),"prices")
    gain=x.transpose(2,0,1,3).reshape(i,m)*1.e6/6.
    rhs=np.zeros(m+1)
    rhs[-1]=1.
    mat=csr_matrix(np.column_stack((-gain,np.ones(i))))
    j=np.arange(m)
    eq=coo_matrix((np.ones(m),(j//a,j)),shape=(n,m+1)).tocsr()
    result=linprog(-rhs,A_ub=mat,b_ub=np.zeros(i),A_eq=eq,b_eq=np.ones(n),
                   bounds=[(0.,1.)]*m+[(None,None)],method="highs",
                   options={"dual_feasibility_tolerance":1.e-9,"primal_feasibility_tolerance":1.e-9})
    require(result.success,"LP")
    v=np.maximum(-result.ineqlin.marginals,0.)
    v/=v.sum()
    # A single common distribution, then the best action for each public prefix.
    top=float((v@gain).reshape(n,a).max(1).sum()/1.e6)
    row=np.maximum(result.x[:-1],0.).reshape(p,f,a)
    # Drop all gratuitous switches on exactly zero-gain rows including unseen choices.
    row[:,:,0]+=(row[:,:,1:]*(np.abs(x[:,:,:,1:]).max(2)==0.)).sum(2)
    row[:,:,1:]*=np.abs(x[:,:,:,1:]).max(2)>0.
    row/=row.sum(2,keepdims=True)
    ticks=settle(row)
    hard=np.eye(8)[ticks.argmax(2)]
    initial=float(evaluate(x,row).min())
    val=float(evaluate(x,ticks/Q).min())
    other=float(evaluate(x,hard).min())
    require(initial<=top+1.e-10 and abs(initial+result.fun/1.e6)<1.e-9 and val<=top+1.e-10,"dual")
    return ticks/Q,hard,dict(upper=top,primal=initial,q24=val,hard=other,
                            mixed=int((ticks.max(2)<Q).sum()),steps=result.nit)
