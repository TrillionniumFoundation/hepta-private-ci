"""Choose what to deliver independently of what to refine. Exploratory old splits only."""
from pathlib import Path
import sys
import json
import math
import numpy as np
import torch
import natural as nt
from recourse import TILES, MASK, conditional_choices, late_actions, solve

REQUIRED=np.tile([1,3,13,15],4)
# Utility of an omitted optional output, expressed as a loss. Scenario values,
# not elicited human preferences. Absent text is infeasible.
OMIT=np.array([.03,.007,.006])
PAIR=.004


def integrate(raw):
    # axes early/middle [row,delivery], late [row,update,delivery].
    def measure(scores):
        s=scores.numpy()
        mask=(MASK[:,None] & np.array([2,4,8]))>0
        q=s[...,None,2:5]*np.array([2.,30.,30.])
        cost=np.where(mask,q,OMIT).sum(-1)
        cost+=np.where(mask[:,1]&mask[:,2],10*s[...,None,5],PAIR*(mask[:,1]!=mask[:,2]))
        p=s[...,None,1]
        return np.exp(nt.GAMMA*cost)*(p+(1-p)*math.exp(nt.GAMMA))
    e,m,l=map(measure,raw)
    for x,y in zip((e,m,l),raw,strict=True):
        assert np.allclose(x[...,-1],y[...,0].numpy(),atol=1.e-12,rtol=1.e-12)
    return e,m,l


def forecast(law,h,losses):
    w,d,g,p,q=mixing_external(law,h)
    e,m,l=losses
    return w@e,d@m,(g@l.reshape(len(e),64)).reshape(len(w),2,2,8,8),p,q


def mixing_external(law,h):
    d=((h[:,None,:]-law.h)/law.sigma)**2
    r=-.5*(d[:,:,:4].mean(2)+.25*d[:,:,4:].mean(2))
    w=np.exp(r-r.max(1,keepdims=True))
    w=.95*w/w.sum(1,keepdims=True)+.05/len(law.h)
    a=w[:,None,:]*(law.b==np.arange(2)[:,None])
    a/=a.sum(2,keepdims=True)
    g=a[:,:,None,:]*(law.c==np.arange(2)[:,None])
    g/=g.sum(3,keepdims=True)
    return w,a,g,w@law.b,a@law.c


def compress(full,legal):
    # Assign the score for U intersect D to each update U. Removing the redundant
    # heads only lowers cost; for every redundant choice the cheaper copy is legal.
    e,m,l,p,q=full
    u=MASK[:,None]&MASK
    a=np.where(legal,e,np.inf)
    b=np.where(legal[:,None,:],m,np.inf)
    c=np.where(legal[:,None,None,None,:],l[...,u//2,np.arange(8)],np.inf)
    actions=[z.argmin(-1) for z in (a,b,c)]
    table=tuple(z.min(-1) for z in (a,b,c))+(p,q)
    return table,actions


def prefit(losses):
    e,m,l=losses
    # Nominal 8/4/4 proportions and one per-row limit at the mean capacity.
    # Mode chosen on FIT only. The actual comparison reoptimizes recourse.
    v=.5*e.mean(0)+.25*m.mean(0)+.25*l.mean(0)[TILES<=193].min(0)
    ok=MASK[None,:]&REQUIRED[:,None]==REQUIRED[:,None]
    return np.where(ok,v,np.inf).argmin(1)


def decide(law,h,values,read_u,read_v):
    full=forecast(law,h,values)
    legal=MASK[None,:]&REQUIRED[:,None]==REQUIRED[:,None]
    fixed=prefit(values)
    results={}
    for mode,avail in [('joint',legal),('prefit',np.arange(8)==fixed[:,None]),
                       ('all',np.broadcast_to(np.arange(8)==7,legal.shape))]:
        tab,policy=compress(full,avail)
        if mode=='all':
            for z,r in zip(tab,law.table(h),strict=True):
                assert np.allclose(z,r,atol=1.e-11,rtol=0.)
        plan=solve(*tab)
        for static in ([False,True] if mode=='joint' else [False]):
            s=plan['fixed_S'] if static else plan['S']
            b=(read_u(s)>law.cut[0]).astype(int)
            t=plan['fixed_T'] if static else conditional_choices(plan['T_table'],16,s,b[None,:])[0][0]
            g=b[np.searchsorted(s,t)]
            c=(read_v(t)>law.cut[1]).astype(int)
            update=late_actions(tab[2][t,g,c],772)
            delivery=policy[0].copy()
            delivery[s]=policy[1][s,b]
            delivery[t]=policy[2][t,g,c,update]
            assert (MASK[delivery]&REQUIRED==REQUIRED).all()
            actual=(MASK[update]&MASK[delivery[t]])//2
            assert TILES[actual].sum()<=772
            model=plan['static'] if static else plan['value']
            results['committed' if static else mode]=(s,t,delivery,actual,model)
    assert results['joint'][-1]<=min(v[-1] for v in results.values())+1.e-9
    return results


@torch.inference_mode()
def main(root,folder,seed):
    nt.configure()
    x=nt.first(root,folder,'fit')
    u=nt.mid(root,'fit',range(96))
    z=nt.reveal(root,'fit',range(96))
    pair=nt.read_pair(root,folder,seed)
    raw=nt.score_matrices(pair,x,u,z,nt.targets(root,'fit'))
    law=nt.Law(nt.features(x,u,z),raw)
    values=integrate(raw)
    rows=[]
    for key in ('evaluation','external','replica'):
        x=nt.first(root,folder,key)
        z=nt.reveal(root,key,range(len(x[0])))
        pm=nt.mid(root,key,range(len(x[0])))
        h,u,v=nt.features(x,pm,z)
        acts=[(sp,ix,decide(law,h[ix],values,lambda t:u[ix[t]],lambda t:v[ix[t]]))
              for sp,ix in nt.group(root,key,x)]
        e,m,l=integrate(nt.score_matrices(pair,x,pm,z,nt.targets(root,key)))
        for sp,ix,d in acts:
            entry={}
            for name,(s,t,delivery,update,value) in d.items():
                moment=e[ix,delivery].copy()
                moment[s]=m[ix[s],delivery[s]]
                moment[t]=l[ix[t],update,delivery[t]]
                entry[name]=dict(mean=moment.mean(),model=value/16,
                   required_means=moment.reshape(4,4).mean(0).tolist(),
                   delivered=np.bincount(delivery,minlength=8).tolist(),
                   tiles=int(TILES[update].sum()))
            rows.append(dict(speaker=sp,cohort=key,results=entry))
    report=dict(seed=seed,omission=OMIT.tolist(),pair=PAIR,required=REQUIRED.tolist(),
                fixed=MASK[prefit(values)].tolist(),rows=rows,
                pooled={k:float(np.log(np.mean([z['results'][k]['mean'] for z in rows]))/nt.GAMMA)
                        for k in entry})
    print(json.dumps(report,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:3]),int(sys.argv[3]))
