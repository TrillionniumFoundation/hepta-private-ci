"""Assignment, common-draw optimality, and Bayes delivery with three bijective media."""
from itertools import product, permutations
import math
import numpy as np
from action_metrics import require
from successor_metrics import score,quality


def assign(cost):
    """A minimum-cost injection from rows to columns, with a dual check."""
    n,m=cost.shape
    require(0<n<=m and np.isfinite(cost).all(),'assignment')
    u,v=np.zeros(n+1),np.zeros(m+1)
    owner=np.zeros(m+1,dtype=int)
    prev=np.zeros(m+1,dtype=int)
    for i in range(1,n+1):
        owner[0]=i
        j=0
        active=np.zeros(m+1,dtype=bool)
        gap=np.full(m+1,np.inf)
        while owner[j]:
            active[j]=True
            row=owner[j]
            open_=np.flatnonzero(~active)
            d=cost[row-1,open_-1]-u[row]-v[open_]
            improve=d<gap[open_]
            better=open_[improve]
            gap[better]=d[improve]
            prev[better]=j
            j=open_[gap[open_].argmin()]
            step=gap[j]
            u[owner[active]]+=step
            v[active]-=step
            gap[open_]-=step
        while j:
            owner[j]=owner[prev[j]]
            j=prev[j]
    out=np.zeros(n,dtype=int)
    cols=np.flatnonzero(owner[1:])
    out[owner[cols+1]-1]=cols
    value=cost[np.arange(n),out].sum()
    require(len(np.unique(out))==n and np.max(u[1:,None]+v[None,1:]-cost)<1e-10 and
        max(v[1:])<1e-10 and abs(value-u[1:].sum()-v[1:].sum())<1e-10,'dual')
    return out


def infer(keys,valid):
    ids=[np.flatnonzero(v) for v in valid]
    x=keys[1,ids[1]]
    a=x@keys[0,ids[0]].T
    loss=a.max(1,keepdims=True)-a
    t=a.argmax(-1)
    t[assign(loss.T)]=np.arange(len(ids[0]))
    links=[ids[0][t],ids[1]]
    for m in (2,3):
        links.append(ids[m][assign(-(x@keys[m,ids[m]].T))])
    return np.stack(links,-1)


def gain(eta):
    h=np.arange(5)
    return -np.expm1(-eta*(h/8+(h==4)/2))


def best(q,tags,eta=1.):
    """Pick a text key and three media indices maximizing expected utility under q."""
    g=gain(eta)
    plain=-np.expm1(-eta*np.arange(5)/8)
    tags=np.asarray(tags)
    top=-np.inf
    for key in np.unique(tags):
        h=(tags==key).astype(int)
        value=q@plain[h]
        counts=h.copy()
        choices=[]
        for _ in range(3):
            delta=q*(plain[counts+1]-plain[counts])
            j=delta.argmax()
            counts[j]+=1
            choices.append(int(j))
            value+=delta[j]
        value+=q@(g[counts]-plain[counts])
        if value>top:
            top,sol=value,(int(key),*choices)
        same=np.where(h,q,-1.).argmax()
        value=(q@h)*g[1]+q[same]*(g[4]-g[1])
        if value>top:
            top,sol=value,(int(key),int(same),int(same),int(same))
    return sol,float(top)


def model_score(sol,q,tags,eta):
    h=(tags==sol[0])+np.bincount(sol[1:],minlength=len(q))
    return float(q@gain(eta)[h])


def candidate(q,link,truth):
    hit=link==truth[None,:]
    marg=q@hit
    common=q@quality(hit.astype(float),33)
    independent=quality(marg,33)
    require(np.max(abs(common[:4]-independent[:4]))<1e-13,'margins')
    tag=link[:,0]
    text_law=np.bincount(tag,weights=q)
    j=int(q.argmax())
    sol,top=best(q,tag)
    largest=(int(text_law.argmax()),j,j,j)
    shared=(int(tag[j]),j,j,j)
    scores=[model_score(k,q,tag,1.) for k in (sol,largest,shared)]
    require(abs(scores[0]-top)<1e-12 and min(top-x for x in scores)>-1e-12,'Bayes')
    def measured(x):
        action=np.array([x[0],*[link[x[m],m] for m in (1,2,3)]])
        return quality((action==truth).astype(float),33)
    return dict(common=common,independent=independent,mode=measured(largest),
                shared=measured(shared),bayes=measured(sol)),int(sol!=shared),float(top-scores[-1])


def distribution(scores,beta):
    z=scores*beta
    a=np.exp(z-z.max(-1,keepdims=True))
    return a/a.sum(-1,keepdims=True)


def run(keys,valid,x,y,w,matched,privileged,setting=None):
    col=np.arange(4)
    links=matched if privileged else np.stack([infer(keys,v) for v in valid])
    n=len(x)
    require(valid[np.arange(n)[:,None,None],col,links].all() and
            np.array_equal(matched[:,:,1],links[:,:,1]),'admissible')
    require(all(len(set(u))==links.shape[1] for u in links[:,:,1:].transpose(0,2,1).reshape(-1,links.shape[1])),
            'bijection')
    sim=np.einsum('ntd,nktd->nkt',x,keys[col,links])
    opts={'image':sim[:,:,1],'mixed':sim.mean(-1)}
    if setting is None:
        eq=quality((links==y[:,None]).astype(float),33)[...,7]
        def loss(k):
            return float(w@(distribution(opts[k[0]],k[1])*eq).sum(-1))
        setting=min(product(opts,(.5,2,5,10,20,40,80)),key=loss)
    a,b=setting
    prob=distribution(opts[a],b)
    outputs=[candidate(q,k,t) for q,k,t in zip(prob,links,y,strict=True)]
    z={name:np.stack([o[0][name] for o in outputs]) for name in outputs[0][0]}
    diff=z['independent'][:,7]-z['common'][:,7]
    g=gain(1.)
    p=z['common'][:,:4]
    upper=np.exp(33/256)*(1-p[:,0]*g[1]-p[:,1:].sum(1)*(g[4]-g[1])/3)
    gap=z['common'][:,7]-upper
    require(min(gap)>-1e-12,'universal bound')
    if privileged:
        require(max(gap)<1e-12 and min(diff)>-1e-12,'common draw')
    return dict(setting=setting,scores={k:score(v,w) for k,v in z.items()},
           alignment=(w@(links==matched).mean(1)).tolist(),min_advantage=float(diff.min()),
           upper_distance=float(w@gap),max_distance=float(gap.max()),
           bayes_disagreements=sum(o[1] for o in outputs),bayes_model_gain=float(w@[o[2] for o in outputs]))
