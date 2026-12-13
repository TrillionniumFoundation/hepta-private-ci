"""Joint conditional moment optimization, two purchases, four delivery heads.
All terminal M entries are conditional expectations, never realized target errors.
Only numpy is needed. Scores are in loss units before the final logarithm.
"""
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np

MASK=np.arange(1,16,2)
TILES=np.array([1,65,49,113,193,257,241,305])


@lru_cache(maxsize=48)
def combos(n,k):
    return np.array(list(itertools.combinations(range(n),k)),dtype=np.int32)


@lru_cache(maxsize=20)
def bits(n):
    return ((np.arange(1<<n)[:,None]>>np.arange(n))&1).astype(np.int32)


def product_prob(p):
    return np.where(bits(p.shape[-1]),p[...,None,:],1-p[...,None,:]).prod(-1)


def pair_choices(left,right):
    return (left[..., :,None]+right[...,None,:]).reshape(*left.shape[:-1],64)


@lru_cache(maxsize=10)
def layout(cap):
    if not 4<=cap<=1220:
        raise ValueError('infeasible or excessive capacity')
    prices=(TILES[:,None]+TILES[None,:]).flatten()
    order=np.argsort(prices,kind='stable')
    last=np.searchsorted(prices[order],cap-prices,side='right')-1
    return order,last


def late_min(v,cap):
    # Four rows, eight text-including masks each. Meet in the middle.
    order,last=layout(cap)
    a=pair_choices(v[...,0,:],v[...,1,:])
    b=pair_choices(v[...,2,:],v[...,3,:])
    prefix=np.minimum.accumulate(b[...,order],axis=-1)
    valid=last>=0
    return (a[...,valid]+prefix[...,last[valid]]).min(-1)


def late_actions(v,cap):
    # Recover one minimizer. Ties use AB order then CD order.
    price=(TILES[:,None]+TILES).flatten()
    a=pair_choices(v[...,0,:],v[...,1,:])
    b=pair_choices(v[...,2,:],v[...,3,:])
    legal=price[:,None]+price<=cap
    scores=np.where(legal,a[..., :,None]+b[...,None,:],np.inf)
    k=scores.reshape(*a.shape[:-1],4096).argmin(-1)
    idx=(k[...,None]//np.array([512,64,8,1]))%8
    assert (TILES[idx].sum(-1)<=cap).all()
    return idx


def validate(e,m,l,p,q,cap,h):
    n=len(e)
    if not 4<=h<=min(n,8) or n>16:
        raise ValueError('need 4 <= h <= min(n,8), n<=16')
    if [x.shape for x in (e,m,l,p,q)]!=[(n,),(n,2),(n,2,2,8),(n,),(n,2)]:
        raise ValueError('table dimensions')
    for x in e,m,l,p,q:
        if not np.isfinite(x).all() or abs(x).max()>1.e100:
            raise ValueError('non-finite or too large')
    if any((x<0).any() or (x>1).any() for x in (p,q)):
        raise ValueError('probabilities')
    layout(cap)


def second_table(m,l,q,cap):
    # Joint gain on each four-member T after observing its middle states.
    n=len(m)
    bb=bits(4)
    ans=[]
    for batch in range(0,len(combos(n,4)),40):
        t=combos(n,4)[batch:batch+40]
        rows=t[:,None,:]
        before=m[rows,bb].sum(-1)
        weights=product_prob(q[rows,bb])
        late=l[rows[:,:,None,:],bb[:,None,:],bb[None,:,:]]
        best=late_min(late,cap)
        ans.append(before-(best*weights).sum(-1))
    return np.concatenate(ans)


@lru_cache(maxsize=32)
def parents(n,k):
    table=combos(n,k)
    powers=1<<np.arange(n)
    prev=(1<<combos(n,k-1)).sum(-1)
    lookup=np.full(1<<n,-1,dtype=np.int32)
    lookup[prev]=np.arange(len(prev))
    ids=lookup[(1<<table).sum(-1)[:,None]-powers[table]]
    codes=np.arange(1<<k,dtype=np.int32)
    subcodes=[]
    for j in range(k):
        subcodes.append((codes&((1<<j)-1))|((codes>>(j+1))<<j))
    assert ids.min()>=0
    return ids,np.array(subcodes)


def lift(table,n,h):
    # A history on U extends the values on its one-deletion restrictions.
    for k in range(5,h+1):
        ids,z=parents(n,k)
        v=table[ids[:,[0]],z[0]]
        for j in range(1,k):
            np.maximum(v,table[ids[:,[j]],z[j]],out=v)
        table=v
    return table


def conditional_choices(tables,n,chosen,mid):
    # mid has shape (number of observations, h), no final outcomes.
    loc=combos(len(chosen),4)
    lookup=np.full(1<<n,-1,dtype=np.int32)
    lookup[(1<<combos(n,4)).sum(1)]=np.arange(len(tables))
    ids=lookup[(1<<chosen[loc]).sum(1)]
    codes=mid[:,loc]@(1<<np.arange(4))
    vals=tables[ids,codes]
    winner=vals.argmax(1)
    return chosen[loc[winner]],vals[np.arange(len(winner)),winner]


def solve(e,m,l,p,q,cap=772,h=8):
    validate(e,m,l,p,q,cap,h)
    n=len(e)
    candidates=combos(n,h)
    table=second_table(m,l,q,cap)
    best=lift(table,n,h)
    mean_mid=m[:,0]+p*(m[:,1]-m[:,0])
    cost=e.sum()+(mean_mid-e)[candidates].sum(-1)
    fixed_gain=(table*product_prob(p[combos(n,4)])).sum(-1,keepdims=True)
    static=cost-lift(fixed_gain.repeat(16,axis=1),n,h)[:,0]
    adaptive=cost.copy()
    for start in range(0,len(candidates),512):
        sl=slice(start,start+512)
        adaptive[sl]-=(best[sl]*product_prob(p[candidates[sl]])).sum(-1)
    i,j=adaptive.argmin(),static.argmin()
    s=candidates[i]
    t=conditional_choices(fixed_gain.repeat(16,axis=1),n,candidates[j],bits(h)[:1])[0][0]
    assert (adaptive<=static+1e-8*(1+abs(static))).all()
    return dict(value=adaptive[i],S=s.copy(),T_table=table,static=static[j],
                fixed_S=candidates[j].copy(),fixed_T=t.copy(),plans=len(candidates),
                runner_gap=(np.partition(adaptive,1)[1]-adaptive[i]) if len(adaptive)>1 else None)


def derivative(e,m,l,p,q,plan,cap=772):
    """Unnormalized moment gradients of the chosen adaptive policy.
    Stable across probability boundaries. Mask ties use an active branch.
    """
    s=plan['S']
    b=bits(len(s))
    t,gain=conditional_choices(plan['T_table'],len(e),s,b)
    middle=m[s,b].sum(-1)-gain
    bp=product_prob(p[s])
    de=np.ones_like(e)
    de[s]=0
    dm=np.zeros_like(m)
    dl=np.zeros_like(l)
    dp=np.zeros_like(p)
    dq=np.zeros_like(q)
    for j,row in enumerate(s):
        mask=np.arange(len(s))!=j
        dp[row]=(np.where(b[:,j],1,-1)*middle*
                 np.where(b[:,mask],p[s][mask],1-p[s][mask]).prod(1)).sum()
    # Merge middle histories inducing the same selected rows and atoms.
    mass={}
    for z,selected,w in zip(b,t,bp,strict=True):
        refresh=set(selected)
        for j,r in enumerate(s):
            if r not in refresh:
                dm[r,z[j]]+=w
        key=tuple((int(r),int(z[np.searchsorted(s,r)])) for r in selected)
        mass[key]=mass.get(key,0.)+w
    c=bits(4)
    for key,w in mass.items():
        ids=np.array(key)
        rows,z=ids[:,0],ids[:,1]
        prob=q[rows,z]
        weights=product_prob(prob)
        opts=l[rows,z,c]
        actions=late_actions(opts,cap)
        values=np.take_along_axis(opts,actions[...,None],-1)[...,0].sum(-1)
        for j,row in enumerate(rows):
            np.add.at(dl[row,z[j]],(c[:,j],actions[:,j]),w*weights)
            other=np.arange(4)!=j
            dq[row,z[j]]+=w*(np.where(c[:,j],1,-1)*values*
                 np.where(c[:,other],prob[other],1-prob[other]).prod(1)).sum()
    assert np.isclose(de.sum()+dm.sum()+dl.sum(),len(e))
    assert np.isclose(de@e+(dm*m).sum()+(dl*l).sum(),plan['value'],rtol=1.e-11)
    return de,dm,dl,dp,dq
