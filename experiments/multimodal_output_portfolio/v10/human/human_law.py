"""Optimal risk-sensitive reports and hard-quota allocation for an observed panel law."""
import numpy as np
from scipy.special import logsumexp


def law(p):
    x=np.asarray(p,float)
    if x.ndim<1 or x.shape[-1]<2 or not np.isfinite(x).all() or x.min()<0:
        raise ValueError("nonnegative finite probability matrix required")
    if not np.allclose(x.sum(-1),1.,rtol=0,atol=1.e-10):
        raise ValueError("rows must sum to one")
    return x


def simplex_report(p,eta):
    """Solve q_i proportional to p_i exp(-eta q_i) in batch, including zero masses."""
    p=law(p)
    if not np.isfinite(eta) or not 0<=eta<=8:
        raise ValueError("expected eta in [0,8]")
    if eta==0:
        return p.copy()
    # Fixed point target softmax(log p - eta q). Gradient on the whole probability span.
    # Hessian I + eta * categorical covariance has spectrum in [1,1+eta/2].
    q=p.copy()
    step=1./(1.+eta/2.)
    for k in range(180):
        target=p*np.exp(-eta*q)
        target/=target.sum(-1,keepdims=True)
        if np.max(np.abs(q-target))<=2.e-13:
            break
        q+=step*(target-q)
    else:
        raise ArithmeticError("report did not converge")
    return q


def brier(q):
    q=law(q)
    return (1.+np.sum(q*q,axis=-1,keepdims=True))/2.-q


def criterion(p,loss,eta):
    p=law(p)
    if p.shape!=loss.shape or np.any(~np.isfinite(loss)):
        raise ValueError("invalid loss table")
    if eta==0:
        return np.sum(p*loss,axis=-1)
    # expm1 / eta has the same ordering as exponential moments and a continuous limit.
    return np.sum(p*np.expm1(eta*loss),axis=-1)/eta


def ce(cost,eta):
    return np.log1p(eta*cost)/eta if eta else np.array(cost)


def joint_report(p,targets,eta,weight):
    """For each request and channel return risk-optimal report, label losses and predicted costs."""
    if not np.isfinite(weight) or not 0<=weight<=1 or not 0<=eta<=8:
        raise ValueError("out of range")
    p=law(p)
    if p.ndim!=3 or targets.shape!=(len(p),) or targets.min()<0 or targets.max()>=p.shape[2]:
        raise ValueError("wrong target shape")
    bad=(np.arange(p.shape[-1])[None,None,:]!=targets[:,None,None]).astype(float)
    tilted=p*np.exp(eta*(1.-weight)*bad)
    tilted/=tilted.sum(axis=-1,keepdims=True)
    q=simplex_report(tilted,eta*weight)
    loss=(1.-weight)*bad+weight*brier(q)
    return q,loss,criterion(p,loss,eta)


def allocate(cost,cap):
    """Minimum predicted cost over one delivery per request and at most cap AV deliveries."""
    if cost.ndim!=2 or cost.shape[1]!=3 or not np.isfinite(cost).all():
        raise ValueError("three finite costs per row required")
    if not isinstance(cap,(int,np.integer)) or cap<0 or cap>len(cost):
        raise ValueError("invalid quota")
    selection=np.argmin(cost[:,:2],axis=1)
    gain=cost[np.arange(len(cost)),selection]-cost[:,2]
    order=np.argsort(-gain,kind="stable")[:cap]
    selection[order[gain[order]>0]]=2
    return selection


def batches(cost,seed=175190,batch=16):
    if batch<1:
        raise ValueError("invalid batch size")
    rng=np.random.default_rng(seed)
    perm=rng.permutation(len(cost))
    out=np.empty(len(cost),int)
    capacity=0
    for i in range(0,len(perm),batch):
        idx=perm[i:i+batch]
        out[idx]=allocate(cost[idx],len(idx)//4)
        capacity+=len(idx)//4
    return out,capacity


def paired(costs,actor,eta,pairs,seed=720694):
    """Actor means of moments. No claim of independence across common raters."""
    people=np.unique(actor)
    # Equal actors, equal clips within an actor, equal votes within a clip.
    groups=[np.flatnonzero(actor==s) for s in people]
    means={key:np.array([np.mean(vals[b]) for b in groups]) for key,vals in costs.items()}
    points={key:float(ce(v.mean(),eta)) for key,v in means.items()}
    sample=np.random.default_rng(seed).integers(len(people),size=(9999,len(people)))
    contrasts={}
    for k,j in pairs:
        a,b=means[k],means[j]
        gap=ce(a[sample].mean(1),eta)-ce(b[sample].mean(1),eta)
        lo,hi=np.quantile(gap,[.025,.975])
        contrasts[k+"-"+j]=[points[k]-points[j],float(lo),float(hi),int(np.sum(a<b))]
    return dict(score=points,pairs=contrasts)
