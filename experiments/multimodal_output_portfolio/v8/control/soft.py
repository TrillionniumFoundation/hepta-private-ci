"""Entropy-regularized training over legal strategies, in exponential moment units."""
from math import log
import numpy as np
from recourse import (bits, combos, parents, layout, TILES, pair_choices,
                      product_prob, validate)


def combine(a,b,cap,tau):
    order,last=layout(cap)
    inside=last>=0
    prefix=np.logaddexp.accumulate(-b[...,order]/tau,axis=-1)
    return np.where(inside,prefix[...,last]-a/tau,-np.inf)


def soft_late(v,cap,tau,reverse=False):
    # Sum over all legal pairs without building the 4096-column joint tensor.
    a=pair_choices(v[...,0,:],v[...,1,:])
    b=pair_choices(v[...,2,:],v[...,3,:])
    log_a=combine(a,b,cap,tau)
    z=np.logaddexp.reduce(log_a,axis=-1)
    count=int((layout(cap)[1]+1).sum())
    value=-tau*(z-log(count))
    if not reverse:
        return value
    marginal=[]
    for log_weight in (log_a,combine(b,a,cap,tau)):
        w=np.exp(log_weight-z[...,None]).reshape(*z.shape,8,8)
        marginal.extend([w.sum(-1),w.sum(-2)])
    return value,np.stack(marginal,axis=-2)


def cond_derivative(p,values):
    # p [M,d]; values [M,2**d]. Do not divide by zero at probability boundaries.
    d=p.shape[1]
    obs=bits(d)
    g=np.empty_like(p)
    for j in range(d):
        keep=np.arange(d)!=j
        w=np.where(obs[:,keep],p[:,None,keep],1-p[:,None,keep]).prod(-1)
        g[:,j]=((2*obs[:,j]-1)*w*values).sum(1)
    return g


def soft_policy(tab,tau,h=8,cap=772,grad=False):
    e,m,l,p,q=tab
    validate(*tab,cap,h)
    if tau<=0 or not np.isfinite(tau):
        raise ValueError('positive temperature required')
    n=len(e)
    b=bits(4)
    c=b
    ts=combos(n,4)
    def late(t,reverse):
        ids=t[:,None,:]
        x=l[ids[:,:,None,:],b[:,None,:],c[None,:,:]]
        cont=q[ids,b]
        w=product_prob(cont)
        base=m[ids,b].sum(-1)
        if not reverse:
            return base-(soft_late(x,cap,tau)*w).sum(-1)
        val,d=soft_late(x,cap,tau,True)
        dq=cond_derivative(cont.reshape(-1,4),val.reshape(-1,16)).reshape(cont.shape)
        return d,w,dq
    step=24
    gain=np.concatenate([late(ts[j:j+step],False) for j in range(0,len(ts),step)])
    levels={4:gain}
    for k in range(5,h+1):
        ids,codes=parents(n,k)
        v=levels[k-1]
        a=v[ids[:,[0]],codes[0]]/tau
        for j in range(1,k):
            np.logaddexp(a,v[ids[:,[j]],codes[j]]/tau,out=a)
        levels[k]=tau*(a-log(k))
    ss=combos(n,h)
    z=bits(h)
    base=e.sum()-e[ss].sum(1)
    values=[]
    for j in range(0,len(ss),128):
        s=ss[j:j+128]
        total=m[s[:,None],z].sum(-1)-levels[h][j:j+128]
        values.append(base[j:j+128]+(product_prob(p[s])*total).sum(-1))
    scores=np.concatenate(values)
    low=scores.min()
    weights=np.exp((low-scores)/tau)
    result=float(low-tau*np.log(weights.mean()))
    if not grad:
        return result
    pi=weights/weights.sum()
    de=np.ones_like(e)
    dm=np.zeros_like(m)
    dl=np.zeros_like(l)
    dp=np.zeros_like(p)
    dq=np.zeros_like(q)
    adj=np.empty_like(levels[h])
    for j in range(0,len(ss),128):
        sl=slice(j,j+128)
        s=ss[sl]
        total=m[s[:,None],z].sum(-1)-levels[h][sl]
        mass=pi[sl,None]
        adj[sl]=mass*product_prob(p[s])
        np.add.at(de,s,-np.broadcast_to(mass,s.shape))
        np.add.at(dp,s,mass*cond_derivative(p[s],total))
        np.add.at(dm,(s[:,None],z),adj[sl,:,None])
    for k in range(h,4,-1):
        ids,codes=parents(n,k)
        prev=levels[k-1]
        tmp=np.zeros_like(prev)
        for j in range(k):
            loc=ids[:,[j]],codes[j]
            transition=np.exp((prev[loc]-levels[k])/tau)/k
            np.add.at(tmp,loc,adj*transition)
        adj=tmp
    assert np.isclose(adj.sum(),1.)
    for j in range(0,len(ts),step):
        t=ts[j:j+step]
        idx=t[:,None,:]
        mass=adj[j:j+step]
        d,w,partial=late(t,True)
        np.add.at(dm,(idx,b),-mass[...,None])
        np.add.at(dq,(idx,b),mass[...,None]*partial)
        np.add.at(dl,(idx[:,:,None,:],b[:,None,:],c[None,:,:]),
                  (mass[:,:,None]*w)[...,None,None]*d)
    assert np.isclose(de.sum(),n-h) and np.isclose(dm.sum(),h-4) and np.isclose(dl.sum(),4)
    expected=float(e@de+(m*dm).sum()+(l*dl).sum())
    divergence=(result-expected)/tau
    assert divergence>=-1.e-8
    return result,(de,dm,dl,dp,dq),expected,float(divergence)
