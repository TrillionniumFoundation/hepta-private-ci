"""Entropy-regularized training over legal strategies, in exponential moment units."""
from math import log
import numpy as np
from recourse import (bits, combos, parents, layout, TILES, pair_choices,
                      product_prob, validate)


def _float(x):
    if np.iscomplexobj(x):
        raise ValueError('real costs and probabilities required')
    return np.asarray(x,dtype=np.float64)


def _temperature(tau):
    tau=float(tau)
    if tau<=0 or not np.isfinite(tau):
        raise ValueError('positive temperature required')
    return tau


def _extreme(scale,tau):
    # Keep the fast log-domain implementation in its well-scaled range.
    scale=float(scale)
    return tau<scale*1.e-5 or tau>scale*1.e3


def _units(scale,tau):
    # Exact power-of-two change of units. Beyond 1e170 the KL correction
    # to a uniform law is smaller than the least binary64 subnormal.
    unit=float(np.ldexp(1.,np.frexp(scale)[1]-1)) if scale else 1.
    with np.errstate(over='ignore',under='ignore'):
        temp=np.divide(tau,unit)
    return unit,float(np.clip(temp,np.finfo(float).smallest_subnormal,1.e170))


def combine(a,b,cap,tau):
    order,last=layout(cap)
    inside=last>=0
    prefix=np.logaddexp.accumulate(-b[...,order]/tau,axis=-1)
    return np.where(inside,prefix[...,last]-a/tau,-np.inf)


@np.errstate(under='ignore')
def soft_late(v,cap,tau,reverse=False):
    # Sum over all legal pairs without building the 4096-column joint tensor.
    v=_float(v)
    tau=_temperature(tau)
    if v.shape[-2:]!=(4,8) or not np.isfinite(v).all() or abs(v).max()>1.e100:
        raise ValueError('invalid late cost table')
    scale=abs(v).max()
    if _extreme(scale,tau):
        unit,temp=_units(scale,tau)
        base,penalty,grad,_=_stable_late(v/unit,cap,temp,reverse)
        value=(base+temp*penalty)*unit
        return (value,grad) if reverse else value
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
    p,values=_float(p),_float(values)
    d=p.shape[1]
    obs=bits(d)
    g=np.empty_like(p)
    for j in range(d):
        keep=np.arange(d)!=j
        w=np.where(obs[:,keep],p[:,None,keep],1-p[:,None,keep]).prod(-1)
        g[:,j]=((2*obs[:,j]-1)*w*values).sum(1)
    return g


@np.errstate(under='ignore')
def soft_policy(tab,tau,h=8,cap=772,grad=False):
    e,m,l,p,q=map(_float,tab)
    validate(e,m,l,p,q,cap,h)
    tau=_temperature(tau)
    scale=max(abs(x).max() for x in (e,m,l))
    if _extreme(scale,tau):
        unit,temp=_units(scale,tau)
        return _stable_policy((e/unit,m/unit,l/unit,p,q),temp,h,cap,grad,unit)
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
    # Protected even inside the ordinary range: for nearly uniform plans the
    # subtraction can lose the whole KL when costs are much larger than tau.
    if tau<=.5*scale and divergence<1.e-11*(scale/tau)**2:
        unit,temp=_units(scale,tau)
        return _stable_policy((e/unit,m/unit,l/unit,p,q),temp,h,cap,True,unit)
    assert divergence>=-1.e-8
    return result,(de,dm,dl,dp,dq),expected,max(0.,float(divergence))


# Extreme temperatures require keeping a node's value as base + tau * penalty.
# Combining these two floats too early destroys the relative mass of tied plans.
# At the cold end base is the hard minimum. At the hot end expm1/log1p
# preserve the contribution of a spread much smaller than the temperature.
def _gaps(x,tau):
    with np.errstate(over='ignore',under='ignore'):
        return np.minimum(x/tau,800.)


def _kl_term(x):
    # exp(x) * x - expm1(x), with no first-order cancellation near zero.
    # Hot-branch log density ratios are smaller than 0.04 in magnitude.
    y=np.full_like(x,1./403200)
    for coefficient in (1./45360,1./5760,1./840,1./144,1./30,1./8,1./3,.5):
        y=coefficient+x*y
    return x*x*y


def _hot_kl(a,b,last,penalty,weights):
    # Chain KL against the *legal* uniform law: first the left pair (prior
    # proportional to the allowed prefix length), then the conditional right.
    size=np.arange(1,65)
    z=-np.log1p(np.cumsum(np.expm1(-b),axis=-1)/size)
    prev=z[...,1:]-z[...,:-1]
    added=z[...,1:]-b[...,1:]
    cost=((size[1:]-1)*_kl_term(prev)+_kl_term(added))/size[1:]
    keep=np.exp(prev)*(size[1:]-1)/size[1:]
    conditional=np.zeros_like(b)
    for j in range(63):
        conditional[...,j+1]=keep[...,j]*conditional[...,j]+cost[...,j]
    idx=np.maximum(last,0)
    ratio=penalty[...,None]-a-z[...,idx]
    prior=(last+1)/(last+1).sum()
    return (prior*_kl_term(ratio)+weights*conditional[...,idx]).sum(-1)


def _pair_stats(left,right,cap,tau):
    order,last=layout(cap)
    j=np.maximum(last,0)
    allowed=last>=0
    count=int((last+1).sum())
    b=right[...,order]
    if tau>1.:
        # Here all normalized costs are bounded and tau is large. Sum the
        # missing mass 1-exp(-x) directly, preserving an O(1/tau) quantity.
        a0=left.min(-1)
        b0=b.min(-1)
        a=(left-a0[...,None])/tau
        b=(b-b0[...,None])/tau
        left_mass=np.exp(-a)
        right_mass=np.exp(-b)
        pref=np.cumsum(right_mass,axis=-1)[...,j]
        weights=np.where(allowed,left_mass*pref,0.)
        loss=(-np.expm1(-a)*(last+1)
              +left_mass*np.cumsum(-np.expm1(-b),axis=-1)[...,j])
        missing=np.where(allowed,loss,0.).sum(-1)/count
        penalty=-np.log1p(-missing)
        weights/=weights.sum(-1,keepdims=True)
        kl=_hot_kl(a,b,last,penalty,weights)
        return a0+b0,penalty,weights,kl
    else:
        # Each budget prefix has its own minimum. Subtracting an independent
        # pair minimum can leave *all feasible joint choices* underflowed.
        minima=np.minimum.accumulate(b,axis=-1)
        old=_gaps(minima[...,:-1]-minima[...,1:],tau)
        new=_gaps(b[...,1:]-minima[...,1:],tau)
        keep,add=np.exp(-old),np.exp(-new)
        z=np.empty_like(b)
        work=np.empty_like(b)
        z[...,0],work[...,0]=1.,0.
        for i in range(63):
            z[...,i+1]=keep[...,i]*z[...,i]+add[...,i]
            work[...,i+1]=(keep[...,i]*(work[...,i]+old[...,i]*z[...,i])
                           +new[...,i]*add[...,i])
        best=np.where(allowed,left+minima[...,j],np.inf)
        base=best.min(-1)
        a=_gaps(best-base[...,None],tau)
        mass=np.exp(-a)
        weights=mass*z[...,j]
        expected=(a*weights+mass*work[...,j]).sum(-1)
        penalty=np.log(count/weights.sum(-1))
    norm=weights.sum(-1)
    kl=np.maximum(0.,penalty-expected/norm)
    return base,penalty,weights/norm[...,None],kl


def _stable_late(v,cap,tau,reverse):
    with np.errstate(under='ignore'):
        a=pair_choices(v[...,0,:],v[...,1,:])
        b=pair_choices(v[...,2,:],v[...,3,:])
        base,penalty,left,kl=_pair_stats(a,b,cap,tau)
        if not reverse:
            return base,penalty,None,None
        right=_pair_stats(b,a,cap,tau)[2]
        marginal=[]
        for pair in (left,right):
            w=pair.reshape(*base.shape,8,8)
            marginal.extend([w.sum(-1),w.sum(-2)])
        return base,penalty,np.stack(marginal,axis=-2),kl


def _mean(p,z):
    # Binary interpolation preserves constant values exactly, including when
    # branch probabilities are neither dyadic nor bounded away from 0 and 1.
    for i in range(p.shape[-1]):
        lo,hi=z[...,::2],z[...,1::2]
        prob=p[...,i,None]
        z=np.where(prob==1.,hi,lo+prob*(hi-lo))
    return z[...,0]


def _level(prev,k,n,tau):
    ids,codes=parents(n,k)
    a,b=prev
    base=a[ids[:,[0]],codes[0]]
    for j in range(1,k):
        np.minimum(base,a[ids[:,[j]],codes[j]],out=base)
    total=np.zeros_like(base)
    for j in range(k):
        key=ids[:,[j]],codes[j]
        x=_gaps(a[key]-base,tau)+b[key]
        total+=np.expm1(-x) if tau>1. else np.exp(-x)
    penalty=-np.log1p(total/k) if tau>1. else -np.log(total/k)
    return base,penalty


@np.errstate(under='ignore')
def _stable_policy(tab,tau,h,cap,grad,unit):
    e,m,l,p,q=tab
    n=len(e)
    b=bits(4)
    ts=combos(n,4)
    def late(t,reverse):
        ids=t[:,None,:]
        x=l[ids[:,:,None,:],b[:,None,:],b[None,:,:]]
        prob=q[ids,b]
        a,d,marg,kl=_stable_late(x,cap,tau,reverse)
        if not reverse:
            return _mean(prob,a)-m[ids,b].sum(-1),_mean(prob,d)
        def deriv(z):
            return cond_derivative(prob.reshape(-1,4),z.reshape(-1,16)).reshape(prob.shape)
        return marg,product_prob(prob),deriv(a)+tau*deriv(d),_mean(prob,kl)
    step=24
    rows=[late(ts[j:j+step],False) for j in range(0,len(ts),step)]
    levels={4:tuple(np.concatenate(v) for v in zip(*rows))}
    for k in range(5,h+1):
        levels[k]=_level(levels[k-1],k,n,tau)
    ss=combos(n,h)
    z=bits(h)
    a,d=levels[h]
    base=e.sum()-e[ss].sum(-1)
    scores=np.empty(len(ss))
    penalty=np.empty(len(ss))
    for j in range(0,len(ss),128):
        sl=slice(j,j+128)
        s=ss[sl]
        current=m[s[:,None],z].sum(-1)+a[sl]
        scores[sl]=base[sl]+_mean(p[s],current)
        penalty[sl]=_mean(p[s],d[sl])
    low=scores.min()
    x=_gaps(scores-low,tau)+penalty
    mass=np.exp(-x)
    correction=-np.log1p(np.expm1(-x).mean()) if tau>1. else -np.log(mass.mean())
    result=float((low+tau*correction)*unit)
    if not grad:
        return result
    pi=mass/mass.sum()
    # Chain rule for KL along the actual decisions. Never divide a rounded
    # difference of two almost identical objective values by a tiny tau.
    divergence=float(_kl_term(correction-x).mean() if tau>1. else pi@(correction-x))
    de=np.ones_like(e)
    dm,dl,dp,dq=(np.zeros_like(t) for t in (m,l,p,q))
    adj=np.empty_like(a)
    for j in range(0,len(ss),128):
        sl=slice(j,j+128)
        s=ss[sl]
        current=m[s[:,None],z].sum(-1)+a[sl]
        weight=pi[sl,None]
        adj[sl]=weight*product_prob(p[s])
        np.add.at(de,s,-np.broadcast_to(weight,s.shape))
        partial=cond_derivative(p[s],current)+tau*cond_derivative(p[s],d[sl])
        np.add.at(dp,s,weight*partial)
        np.add.at(dm,(s[:,None],z),adj[sl,:,None])
    for k in range(h,4,-1):
        ids,codes=parents(n,k)
        a,d=levels[k]
        previous,reg=levels[k-1]
        tmp=np.zeros_like(previous)
        for j in range(k):
            key=ids[:,[j]],codes[j]
            diff=d-(_gaps(previous[key]-a,tau)+reg[key])
            w=adj*np.exp(diff)/k
            divergence+=float((adj*_kl_term(diff)/k if tau>1. else w*diff).sum())
            np.add.at(tmp,key,w)
        adj=tmp
    assert np.isclose(adj.sum(),1.)
    for j in range(0,len(ts),step):
        t=ts[j:j+step]
        ids=t[:,None,:]
        mass=adj[j:j+step]
        marg,w,partial,kl=late(t,True)
        divergence+=float((mass*kl).sum())
        np.add.at(dm,(ids,b),-mass[...,None])
        np.add.at(dq,(ids,b),mass[...,None]*partial)
        np.add.at(dl,(ids[:,:,None,:],b[:,None,:],b[None,:,:]),
                  (mass[:,:,None]*w)[...,None,None]*marg)
    assert np.isclose(de.sum(),n-h) and np.isclose(dm.sum(),h-4) and np.isclose(dl.sum(),4)
    expected=float((e@de+(m*dm).sum()+(l*dl).sum())*unit)
    assert divergence>=-1.e-10
    return result,(de,dm,dl,dp*unit,dq*unit),expected,max(0.,divergence)
