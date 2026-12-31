"""Closed-form low-dimensional covariance correction. No iterative weight updates."""
import numpy as np
from six_states import weights,statistics,marks,W
from six_viterbi import search
from six_encoding import batches
def whiten(stats,reg,rank):
    mu,s,n=stats
    p=(1-reg)*s+reg*np.diag(np.maximum(1.e-14,np.diag(s)))
    l=np.linalg.cholesky(p)
    a=(n@mu)/n.sum()
    centers=np.linalg.solve(l,(mu-a).T).T
    between=centers.T@(centers*n[:,None])
    _,vec=np.linalg.eigh(between)
    v=vec[:,-rank:]
    v=v*np.sign(v[np.argmax(abs(v),axis=0),np.arange(rank)])
    return a,np.linalg.solve(l.T,v)

def derive(x,tags,stats,reg,rank):
    a,d=whiten(stats,reg,rank)
    # Freeze the stored F32 transform before estimating scatter.
    a=a.astype('<f4');d=d.astype('<f4')
    means,_,n=stats
    u=(means-a)@d.astype(float)
    m=np.zeros((len(n),rank,rank))
    # Group by fitting state only. No held recordings are projected for these sums.
    ii=np.flatnonzero(tags>=0)
    order=ii[np.argsort(tags[ii],kind='stable')]
    cuts=np.r_[0,n.astype('i8').cumsum()]
    for j in range(len(n)):
        sel=order[cuts[j]:cuts[j+1]]
        y=(x[sel].astype(float)-a)@d.astype(float)-u[j]
        m[j]=y.T@y/len(sel)
    return dict(center=a,project=d),u,m,n
def correction(u,m,n,shrink):
    # Fit a fresh covariance for each substate in projected coordinates. I is the baseline.
    if not shrink>0:raise ValueError('positive shrinkage')
    r=u.shape[1];I=np.eye(r)
    cov=(m+shrink*I)/(1+shrink)
    np.linalg.cholesky(cov)
    sign,log=np.linalg.slogdet(cov)
    if np.any(sign<=0):raise ValueError('nonpositive')
    q=np.linalg.inv(cov)-I
    coef=np.einsum('ijk,ik->ij',q,u)
    intercept=-.5*(log+np.sum(coef*u,axis=1))
    i,j=np.triu_indices(r)
    squared=(-.5*q[:,i,j])*np.where(i==j,1.,2.)
    terms=np.column_stack((coef,squared,intercept))
    return (terms[:-1]-terms[-1]).astype('<f4')
def project(x,w):
    u=(x.astype(float)-w['center'])@w['project'].astype(float)
    i,j=np.triu_indices(u.shape[-1])
    return np.concatenate((u,u[...,i]*u[...,j]),axis=-1)
def calc(w,x):
    return x.astype(float)@w[:,:-1].astype(float).T+w[:,-1]
def decode(x,offset,mask,w,temp,alpha):
    out=np.full((len(mask),6),-1,dtype='<i4')
    for ids,lens,ix,_ in batches(x,offset,mask,limit=64):
        a=x[ix]
        raw=calc(w['emit'],a)
        if alpha!=0.:raw+=alpha*calc(w['curve'],project(a,w))
        e=(raw*temp).reshape(len(ids),ix.shape[1],W,-1)
        out[ids]=search(e,lens,w['leave'],w['gaps'])[0]
    return out
def fit(x,z,mask,h=9,reg=.08,rank=20,shrink=.25):
    tags,prior=marks(z,mask,h)
    stats=statistics(x,tags,h)
    profile,u,m,n=derive(x,tags,stats,reg,rank)
    return dict(prior,**profile,emit=weights(*stats,reg),curve=correction(u,m,n,shrink))
