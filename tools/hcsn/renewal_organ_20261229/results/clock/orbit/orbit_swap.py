"""A fixed decision rule. Inference receives only binary observation sequences."""
import numpy as np
from clock_fast import vectors
from clock_bayes import _masses,_tables,_integer
from functools import lru_cache

DYN=(1,2,4,5,7,8,9,10,11)
ORDER={32:(4, 30, 0, 1, 26, 6, 19, 27, 10, 16, 17, 12, 29, 25, 20, 11, 24, 15, 18, 22, 9, 2, 31, 21, 3, 8, 7, 5, 14, 23, 28, 13),
       96:(30, 1, 14, 12, 59, 82, 24, 27, 76, 6, 16, 35, 61, 67, 25, 22, 91, 20, 32, 9, 70, 36, 78, 79, 10, 50, 19, 49, 38, 68, 57, 13, 47, 15, 73, 33, 69, 11, 5, 81, 77, 84, 48, 64, 37, 90, 86, 39, 28, 44, 92, 17, 31, 51, 63, 8, 62, 41, 43, 3, 71, 60, 29, 23, 94, 85, 34, 53, 46, 75, 66, 40, 4, 54, 45, 93, 21, 58, 87, 52, 89, 95, 74, 72, 2, 83, 26, 7, 18, 56, 80, 42, 55, 88, 0, 65)}
ARMS=('mirror','all_profiles','initial_strict','unfiltered','maximum','runs')
def require(x):
    if not x:raise ValueError('invalid orbit input')

@lru_cache(maxsize=2)
def permutations(n):
    p=np.array(ORDER[n])
    require(np.array_equal(np.sort(p),np.arange(n)))
    inv=p.argsort()
    q=np.stack([np.roll(p,-i*(n//32))[inv]for i in range(32)])
    q.setflags(write=False)
    return q

def scores(x,kind,controls):
    a=vectors(x,bayes=False)
    pred=np.where(a['hcsn_mix']>0,1,-1).astype('i1')
    v={}
    if controls or 'signed'in kind or 'maximum'in kind:
        u,w=_masses(x)
        p=u.sum(1);q=w.sum(1)
        d=u[:,DYN];e=w[:,DYN]
        if 'signed'in kind:v['signed']=8*(d.sum(1)-e.sum(1))+np.where(pred>0,p,-q)
        if 'maximum'in kind:
            positive=d.max(1)
            negative=e.max(1)
            v['maximum']=4*(positive-negative)+np.where(pred>0,positive,-negative)
    if 'runs'in kind:
        ch=(x[:,1:]!=x[:,:-1]).sum(1)
        v['runs']=(2*x[:,-4:].sum(1)+x[:,-1])*(x.shape[1]+5-ch)
    if not controls:return pred,v,None
    # Reconstruct the old point gate from the two unchanged heads of clock_fast.
    lead=2*a['margins']-2*(a['memory'][:,:,0]-a['memory'][:,:,1])
    fee=8+8*np.all(lead*pred[:,None]>0,axis=1)
    vote=64*(q-p)*pred-fee*np.where(pred>0,p,q)
    test=vote>0
    near=np.abs(vote)<=1e-8*(p+q)
    for i in np.flatnonzero(near):
        b,c=map(sum,_integer(x[i]))
        same,opp=(b,c)if pred[i]>0 else(c,b)
        test[i]=64*(opp-same)>int(fee[i])*same
    allow=pred*x.sum(1)<=0
    return pred,v,dict(point=np.where(test&allow,-pred,pred),no_static=np.where(test,-pred,pred))

def conditional(row):
    # Four unnormalized integer columns for each terminal model.
    # There is no hazard at t=0, even for a model with positive hazard.
    tables=_tables(len(row))
    a=tables[0][int(row[0]>0)]
    pp=[x+y for x,y,_,_ in a]
    mm=[x+y for _,_,x,y in a]
    pm=[0]*12;mp=[0]*12
    for t in range(1,len(row)):
        for k,(u,v,w,z)in enumerate(tables[t][int(row[t]>0)]):
            x,y=pp[k],mp[k]
            pp[k],mp[k]=u*x+v*y,w*x+z*y
            x,y=pm[k],mm[k]
            pm[k],mm[k]=u*x+v*y,w*x+z*y
    return (pp,mp),(pm,mm)

def certificate(old_negative,old_positive):
    # x changes - to +, y + to -. Each branch has the same common denominator.
    pair=zip(conditional(old_negative),conditional(old_positive))
    joint=True
    total=[0]*12
    loss=0
    for (xp,xm),(yp,ym)in pair:
        gain=[a-b-c+d for a,b,c,d in zip(xp,xm,yp,ym)]
        if not 8*sum(gain)>sum(xm)+sum(yp):joint=False
        total=[a+b for a,b in zip(total,gain)]
        loss+=sum(xm)+sum(yp)
    yes=8*sum(total)>loss
    return joint,yes,yes and min(total)>=0

def run(x,arms=('mirror',),*,prune=True,controls=False):
    x=np.asarray(x)
    require(x.ndim==2 and len(x)>0 and x.shape[1]in ORDER and np.isin(x,(-1,1)).all())
    require(arms and set(arms)<=set(ARMS))
    x=x.astype('i1',copy=False)
    g=permutations(x.shape[1])
    kinds={'signed'if k in ('mirror','initial_strict','all_profiles','unfiltered')else k for k in arms}
    old,d,ctl=scores(x,kinds,controls)
    out={'parent':old,**(ctl or {})}
    partner={}
    for k in arms:
        out[k]=old.copy()
        partner[k]=np.full(len(x),-1,dtype='i1')
    # Surviving original rows must be unique extrema within their old-sign class.
    active=np.arange(len(x))
    history=np.empty((len(x),32),dtype='i1')
    history[:,0]=old
    values={k:np.empty((len(x),32),dtype=float)for k in kinds}
    for k in kinds:values[k][:,0]=d[k]
    calls=len(x)
    for first,last in ((1,4),(4,12),(12,32))if prune else ((1,32),):
        if not len(active):break
        rows=x[active][:,g[first:last]].reshape(-1,x.shape[1])
        pred,q,_=scores(rows,kinds,False)
        calls+=len(rows)
        history[active,first:last]=pred.reshape(len(active),-1)
        survive=np.zeros(len(active),dtype=bool)
        a=old[active,None]
        for k in kinds:
            values[k][active,first:last]=q[k].reshape(len(active),-1)
            score=values[k][active,:last]
            # Recompute the prefix condition to avoid changing the active arm per block.
            survive|=~(((history[active,1:last]==a)&(a*score[:,1:]<=a*score[:,0,None])).any(1))
        active=active[survive]
    checks=0
    mirror_rows=0
    for k in sorted(kinds):
        c=values[k][active]
        a=history[active]
        lo=np.where(a>0,c,np.inf);hi=np.where(a<0,c,-np.inf)
        l=lo.min(1);h=hi.max(1)
        ix=lo.argmin(1);iy=hi.argmax(1)
        choose=(l<h)&((lo==l[:,None]).sum(1)==1)&((hi==h[:,None]).sum(1)==1)&((ix==0)|(iy==0))
        chosen=active[choose]
        other=(ix+iy)[choose]
        name='unfiltered'if k=='signed'else k
        if name in arms:
            out[name][chosen]*=-1
            partner[name][chosen]=other
        if k=='signed'and set(arms)&{'mirror','all_profiles','initial_strict'}:
            handshake=np.zeros(len(chosen),dtype=bool)
            if len(chosen)and set(arms)&{'mirror','all_profiles'}:
                # Query only counterfactual observations, with no target or profile input.
                opposite,trans,work=run(-x[chosen],('unfiltered',),prune=prune)
                mirror_rows=work['row_calls']
                handshake=(trans['unfiltered']==other)&(opposite['parent']==-old[chosen])
            for i,j,mirror in zip(chosen,other,handshake):
                if not mirror and 'initial_strict'not in arms:continue
                r=x[i]
                t=r[g[j]]
                strict,ok,profiles=certificate(r,t)if old[i]<0 else certificate(t,r)
                checks+=1
                for name,accepted in (('initial_strict',strict),('mirror',ok and mirror),
                                      ('all_profiles',profiles and mirror)):
                    if name in arms and accepted:
                        out[name][i]*=-1
                        partner[name][i]=j
    return out,partner,dict(row_calls=calls,exact_pair_checks=checks,mirror_rows=mirror_rows)

def predict(x):
    return run(x)[0]['mirror']
