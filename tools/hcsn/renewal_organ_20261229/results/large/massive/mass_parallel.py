"""Simultaneous exact row projections for weakly coupled protected class margins."""
import numpy as np
def require(b,why):
    if not b:raise ValueError(why)
def rows(t,y,m):
    i=np.arange(len(y))
    g=t-t[i,y,None]+m[:,None]
    g[i,y]=0
    seq=np.sort(g,axis=1)[:,::-1]
    opt=np.maximum(0,(np.cumsum(seq,axis=1)/(np.arange(t.shape[1])+2)).max(1))
    c=-np.maximum(g-opt[:,None],0)
    c[i,y]=opt
    return c

def parallel(W,H,y,m,cut,limit=128,tol=1e-11):
    # Coordinate frame starts with an orthonormal basis of all protected rows.
    W=np.array(W,dtype=float);H=np.array(H,dtype=float)
    require(W.ndim==H.ndim==2 and H.shape[1]==W.shape[1] and W.shape[0]>=2
        and 0<=cut<W.shape[1] and H.shape[0]>0,'dimensions')
    require(np.isfinite(W).all()and np.isfinite(H).all(),'finite')
    n,r=H.shape;k=len(W)
    y=np.asarray(y)
    require(y.shape==(n,)and y.dtype.kind in 'iu'and y.min()>=0 and y.max()<k,'label')
    m=np.broadcast_to(np.array(m,dtype=float),(n,))
    require(np.isfinite(m).all()and (m>0).all() and limit>0 and 0<tol<=1e-9,'controls')
    Z=H[:,cut:]
    K=Z@Z.T
    D=np.diag(K)
    require(np.isfinite(K).all() and D.min()>0,'diagonal')
    L=K/D[None,:];np.fill_diagonal(L,0.)
    rho=float(abs(L).sum(1).max())
    require(rho<1-1e-10,'not a certified contraction')
    old=H@W.T
    require(np.isfinite(old).all(),'parent scores')
    c=np.zeros_like(old)
    errors=[]
    for _ in range(limit):
        z=rows(old+L@c,y,m)
        err=float(np.linalg.norm(z-c,axis=1).max())
        require(np.isfinite(err),'nonfinite')
        c=z
        errors.append(err)
        if rho*err/(1-rho)<=tol:break
    else:raise ValueError('convergence')
    beta=c/D[:,None]
    delta=np.zeros_like(W);delta[:,cut:]=beta.T@Z
    ii=np.arange(n)
    logits=H@(W+delta).T
    slack=logits[ii,y,None]-logits-m[:,None]
    slack[ii,y]=0.
    multipliers=-beta.copy();multipliers[ii,y]=0.
    energy=.5*float(np.square(delta).sum())
    linear=float(np.sum(multipliers*(m[:,None]+old-old[ii,y,None])))
    comp=abs(slack*multipliers).max()
    target_sum=abs(beta.sum(1)).max()
    require(np.isfinite(delta).all() and np.isfinite(slack).all() and np.isfinite([energy,linear,comp,target_sum]).all(),'overflow')
    require(slack.min()>=-1e-8 and multipliers.min()>=0 and comp<=1e-8*max(1,energy)
      and target_sum<=1e-10*max(1,abs(beta).max()),'KKT residual')
    rec=dict(rho=rho,updates=len(errors),steps=errors,active_constraints=int((multipliers>1e-12).sum()),
        max_infeasibility=-float(slack.min()),balance=float(target_sum),complementarity=float(comp),
        energy=energy,dual=linear-energy,energy_gap=2*energy-linear,protection_rank=cut)
    return delta,rec
