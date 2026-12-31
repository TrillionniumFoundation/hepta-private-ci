"""Floating heuristic only. Every accepted edit needs separate integer arithmetic."""
from pathlib import Path
import sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r9_layout as f
import r8_adaptive as a
import r8_transfer as tr
import numpy as np
from r9_layout import c
from functools import lru_cache
D=10**6
@lru_cache(1)
def signal():
    _,old,new=c.p.cases()[0]
    x,y=np.array(old.boxes()[0]),np.array(new.boxes()[0])
    return np.flatnonzero((y==1)&(x!=0)),x
def prefix(law):
    name,n,p,h,sw=law
    P=c.r.prefix(law)
    if n==64:
        Y=np.zeros((49,4,2),float)
        for (cc,g),v in a.d.shrink(P).items():
            Y[cc,g]=[z/c.r.H**48 for z in v]
        return Y.reshape(-1,2)
    vec=np.zeros((49,2))
    for (cc,g),v in P.items():vec[cc]+=[z/c.r.H**48 for z in v]
    for i in range(48,n-32):
        t=1 if i in sw else h/8
        vec=(1-t)*vec+t*vec[:,::-1]
    Y=np.zeros((49,17,2))
    Y[:,0]=vec
    for i in range(n-32,n-16):
        t=1 if i in sw else h/8
        tmp=(1-t)*Y+t*Y[:,:,::-1]
        Y=tmp*np.array([p,20-p])/20
        Y[:,1:]+=tmp[:,:-1]*np.array([20-p,p])/20
    return Y.reshape(-1,2)
def tail(law):
    name,n,p,h,sw=law
    i,x=signal()
    A=np.zeros((len(i),2,2));A[:,0,0]=1;A[:,1,1]=1
    for t in range(n-16,n):
        obs=i>>(n-1-t)&1
        v=np.where(obs,p,20-p)/20.
        tr=1 if t in sw else h/8
        A=((1.-tr)*A+tr*A[:,:,::-1])*np.stack((1-v,v),axis=1)[:,None,:]
    _,k=f.tile(n)
    q=np.fromiter(((int(m)>>k).bit_count() for m in i),int)
    idx=(q<<k)+(i% (1<<k))
    Z=np.zeros((f.shape(n)[1],2,2,2))
    np.add.at(Z,(idx,(x[i]>0).astype(int)),A)
    return np.ascontiguousarray(Z.transpose(2,0,1,3)).reshape(2,-1)
def data(n):
    W=f.origin()[2]
    B=c.bits(W)
    bits=np.array([f.lift(n,B,j)for j in range(np.prod(f.shape(n)))])
    tr=[]
    for law in f.laws(n):
        F=prefix(law)
        G=tail(law)
        A=(F@G).reshape(-1,4).T*D
        # a,b original negative, g,t original positive. bit 1 means parent predicts -.
        a0,b,g,t=A
        repair=np.where(bits,b+t,a0+g)
        damage=np.where(bits,a0+g,b+t)
        olddamage=np.where(bits,a0-t,t-a0)
        tr.append((repair-damage,olddamage,damage))
        print(law[0],A.sum(),(repair-damage).max(),flush=True)
    return np.asarray(tr),bits
def summary(n):
    A,P=data(n)
    N=4 if n==64 else 1
    G=A[:,0,:];H=A[:,1,:];L=A[:,2,:]
    mask=(G>0).all(0)
    print('all positive',mask.sum())
    for cap in [1,5,10,50,300]:
        take=mask&(L[:N].max(0)<cap)
        if n==64:take&=(H[1]<0)&(H[3]<0)
        print('cap',cap,'count',take.sum(),'net',G[:,take].sum(1).round(2),'damage',L[:N,take].sum(1).round(2),'parent',H[:N,take].sum(1).round(2))
    if n==64:mask&=(H[1]<0)&(H[3]<0)
    print('singles')
    for i in np.argsort(-G.min(0)*mask)[:5]:
        print(f.key(n,int(i)),G[:,i].round(2),H[:N,i].round(2),L[:N,i].round(2))
if __name__=='__main__':
    for n in f.NAMES:summary(n)
