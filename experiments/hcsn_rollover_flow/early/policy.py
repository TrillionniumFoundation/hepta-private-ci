"""Validation-only budget matching with a mixture of at most two legal stops."""
import numpy as np
from .model import margins,T

GRID=np.r_[np.arange(241)*.005,1.e8]
PLANS=(('force05',T,True,.05),('force075',T,True,.075),('force10',T,True,.10),
       ('reject4_02',4,False,.02),('reject4_05',4,False,.05),
       ('reject8_02',8,False,.02),('reject8_05',8,False,.05))


def locate(margin,levels,deadline):
    above=margin[None,:,:deadline]>=np.asarray(levels)[:,None,None]
    valid=above.any(2)
    start=above.argmax(2)
    return np.where(valid,start,deadline-1),valid


def grid(pred,y,deadline,force):
    labels=pred.argmax(-1)
    idx,accept=locate(margins(pred),GRID,deadline)
    if force:
        accept[:]=True
    correct=labels[np.arange(len(y)),idx]==y.argmax(1)
    return (idx+1).mean(1),accept.mean(1),(accept&~correct).mean(1)


def choose(cost,coverage,wrong,risk,force,bound=None):
    # Linear constraint U-rC<=0 where U is wrong AND accepted probability.
    # Enumerate feasible vertices and all incident two-policy boundary points.
    d=wrong-risk*coverage if bound is None else bound
    safe=np.where(d<=0.)[0]
    bad=np.where(d>0.)[0]
    if len(safe)==0:
        return len(GRID)-1,len(GRID)-1,0.,False
    i,j=np.meshgrid(safe,bad,indexing='ij')
    i=np.r_[safe,i.ravel()]
    j=np.r_[safe,j.ravel()]
    w=np.divide(-d[i],d[j]-d[i],out=np.zeros(len(i)),where=i!=j)
    assert (w>=0).all()and(w<=1.).all()
    def combine(a):
        return a[i]+w*(a[j]-a[i])
    c,v,u=map(combine,(cost,coverage,wrong))
    assert np.max(u-risk*v)<1.e-12
    # For mandatory policies coverage is identically one. Optimize time.
    # For abstention policies optimize coverage, then observation time.
    order=np.lexsort((w,u,c.round(12),-v.round(12)))
    a=order[0]
    feasible=bool(v[a]>0.)
    if not feasible:
        return len(GRID)-1,len(GRID)-1,0.,False
    return i[a],j[a],float(w[a]),True


def lock(pred,y):
    assert np.max(margins(pred))<GRID[-1]
    rows=[]
    cache={}
    for name,h,force,r in PLANS:
        key=h,force
        if key not in cache:
            cache[key]=grid(pred,y,h,force)
        c,v,u=cache[key]
        i,j,w,ok=choose(c,v,u,r,force)
        time,cover,errors=[(1.-w)*a[i]+w*a[j]for a in (c,v,u)]
        rows.append(dict(plan=name,deadline=h,mandatory=int(force),target=r,feasible=int(ok),
                         threshold_a=GRID[i],threshold_b=GRID[j],mix_b=w,
                         val_steps=time,val_coverage=cover,val_error=errors/cover if cover else -1.))
    return rows


def outcomes(pred,y,policy):
    h=int(policy['deadline'])
    forced=bool(int(policy['mandatory']))
    w=float(policy['mix_b'])
    levels=[float(policy[k])for k in ('threshold_a','threshold_b')]
    idx,accept=locate(margins(pred),levels,h)
    if forced:
        accept[:]=True
    chosen=pred.argmax(-1)[np.arange(len(y)),idx]
    label=y.argmax(1)
    final=pred[:,-1].argmax(1)
    right=chosen==label
    base=(final==label)
    def avg(x):
        return (1.-w)*x[0]+w*x[1]
    return dict(steps=avg(idx+1),coverage=avg(accept),wrong=avg(accept&~right),
                before8=avg(accept&(idx<T-1)),by4=avg(accept&(idx<=3)),
                changed=avg(accept&(chosen!=final)),fixed=avg(accept&right&~base),
                lost=avg(accept&~right&base),full_wrong=avg(accept&~base))


def assess(pred,y,who,policy):
    parts=outcomes(pred,y,policy)
    assert np.max(abs(parts['wrong']-parts['full_wrong']-parts['lost']+parts['fixed']))<1e-10
    pool={k:float(v.mean())for k,v in parts.items()}
    pool['error']=pool['wrong']/pool['coverage'] if pool['coverage'] else -1.
    by=np.array([[parts[k][who==i].mean()for k in ('steps','coverage','wrong')]for i in np.unique(who)])
    ok=by[:,1]>0.
    pe=by[ok,2]/by[ok,1]
    r=float(policy['target'])
    pool.update(met_target=int(0<=pool['error']<=r+1e-12),macro_steps=by[:,0].mean(),
                macro_coverage=by[:,1].mean(),macro_error=pe.mean()if len(pe)else -1.,
                max_error=pe.max()if len(pe)else -1.,people_covered=int(ok.sum()),
                people_meeting=int(np.sum(pe<=r+1e-12)))
    return pool,by
