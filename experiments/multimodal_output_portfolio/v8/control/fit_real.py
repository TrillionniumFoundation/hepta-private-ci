"""End-to-end differentiation of the empirical conditional moment on real GRID.
Train only on FIT. Compare against uniform allocation on exactly the same feasible histories.
"""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import torch
import natural as nt
import refine
from recourse import TILES, solve, derivative, late_actions

STEPS=48
H=5


def mixing(fit,ids):
    h,u,v=fit
    b=(u>np.median(u)).astype(int)
    c=(v>np.median(v)).astype(int)
    d=((h[ids,None,:]-h)/np.maximum(h.std(0),1.e-5))**2
    r=-.5*(d[:,:,:4].mean(2)+.25*d[:,:,4:].mean(2))
    r[np.arange(len(ids)),ids]=-np.inf
    w=np.exp(r-r.max(1,keepdims=True))
    w=.95*w/w.sum(1,keepdims=True)+.05*(r!=-np.inf)/(len(h)-1)
    d=w[:,None,:]*(b==np.arange(2)[:,None])
    d/=d.sum(2,keepdims=True)
    g=d[:,:,None,:]*(c==np.arange(2)[:,None])
    g/=g.sum(3,keepdims=True)
    assert np.isfinite(g).all() and not w[np.arange(len(ids)),ids].any()
    return w,d,g,w@b,d@c


def objective(mix,raw,mode,h=H,temp=None):
    w,d,g,p,q=mix
    a,m,l=[t[...,0] for t in raw]
    e=torch.from_numpy(w)@a
    u=torch.from_numpy(d)@m
    v=torch.from_numpy(g)@l
    if mode in ('optimal','adverse'):
        sign=1 if mode=='optimal' else -1
        table=tuple(sign*x.detach().numpy() for x in (e,u,v))+(p,q)
        sol=solve(*table,h=h)
        de,du,dv,_,_=derivative(*table,sol)
        total=e@torch.from_numpy(de)+(u*torch.from_numpy(du)).sum()+(v*torch.from_numpy(dv)).sum()
        assert abs(float(total.detach())-sign*sol['value'])<1e-9
    elif mode=='anneal':
        from soft import soft_policy
        table=tuple(x.detach().numpy() for x in (e,u,v))+(p,q)
        obj,adj,actual,kl=soft_policy(table,temp,h=h,grad=True)
        # The envelope differentiates the active stochastic policy's occupancy.
        # Conditional branch laws are independent of the trained parameters.
        total=sum((x*torch.from_numpy(z)).sum() for x,z in zip((e,u,v),adj[:3],strict=True))
        assert abs(float(total.detach())-actual)<1.e-8
        total=total+temp*kl
        assert abs(float(total.detach())-obj)<1.e-8
    elif mode=='uniform':
        # Uniform S, T and joint legal late action vectors. By symmetry every row
        # has the same marginal. The fixed law factors through the same mix.
        idx=np.indices((8,)*4).reshape(4,-1)
        feasible=idx[:,TILES[idx].sum(0)<=772]
        marginal=torch.from_numpy(np.bincount(feasible[0],minlength=8)/feasible.shape[1])
        assert all(np.array_equal(np.bincount(r,minlength=8),np.bincount(feasible[0],minlength=8))
                   for r in feasible)
        base=torch.from_numpy(w)
        total=(e.sum()*(len(w)-h)+(base@m).sum()*(h-4)+(base@l@marginal).sum()*4)/len(w)
    else:
        raise ValueError(mode)
    return (total/len(w)).log()/nt.GAMMA


def train(root,folder,out,seed,x,pm,z,y,fit,mode,n=8,h=H):
    pair=nt.read_pair(root,folder,seed)
    params=[v for net in pair[:2] for v in net.parameters()]
    for v in params:
        v.requires_grad_(True)
    opt=torch.optim.AdamW(params,lr=0.00035,weight_decay=.002)
    rng=np.random.default_rng(seed+671235)
    curve=[]
    for j in range(STEPS):
        mix=mixing(fit,rng.choice(len(pm),size=n,replace=False))
        opt.zero_grad(set_to_none=True)
        scores=nt.score_matrices(pair,x,pm,z,y)
        risk=objective(mix,scores,mode,h,.4*20**(-j/(STEPS-1)))
        risk.backward()
        norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
        if j in (0,15,31,47):
            curve.append([j+1,float(risk.detach()),float(norm)])
        opt.step()
    path=out/f'model-{seed}-{mode}.pt'
    with path.open('xb') as f:
        torch.save([net.state_dict() for net in pair[:2]],f)
    ref=nt.read_pair(root,folder,seed)
    for model,state in zip(ref[:2],torch.load(path,weights_only=True,map_location='cpu'),strict=True):
        model.load_state_dict(state)
    assert all(torch.equal(a,b) for a,b in zip(params,[v for n in ref[:2] for v in n.parameters()],strict=True))
    return ref,dict(curve=curve,sha=hashlib.sha256(path.read_bytes()).hexdigest(),
                    active_elements=sum(p.numel() for p in params if p.grad is not None))


def choose(law,raw_u,h,query_u,query_v):
    tab=law.table(h)
    sol=solve(*tab)
    s=sol['S']
    u=query_u(s)
    b,j,m,l,p,q=refine.refine(law,raw_u,h[s],u)
    t=nt.top(np.arange(8),u,4)
    c=(query_v(s[t])>law.cut[1]).astype(int)
    mask=late_actions(l[t,j[t],c],772)
    return s,s[t],mask


@torch.inference_mode()
def evaluate(root,folder,key,models,laws,raw_u):
    x=nt.first(root,folder,key)
    z=nt.reveal(root,key,range(len(x[0])))
    pm=nt.mid(root,key,range(len(x[0])))
    h,u,v=nt.features(x,pm,z)
    plans=[]
    for sp,ix in nt.group(root,key,x):
        d={k:choose(law,raw_u,h[ix],lambda t:u[ix[t]],lambda t:v[ix[t]]) for k,law in laws.items()}
        plans.append((sp,ix,d))
    y=nt.targets(root,key)
    data={}
    for name,pair in models.items():
        a,m,l=nt.score_matrices(pair,x,pm,z,y)
        for route in (('old',) if name=='old' else ('old',name)):
            rows=[]
            for sp,ix,d in plans:
                s,t,mask=d[route]
                pred=a[ix].clone()
                pred[s]=m[ix[s]]
                pred[t]=l[ix[t],mask]
                rows.append(dict(speaker=sp,mean=pred.mean(0).tolist(),tiles=int(TILES[mask].sum()),
                                 changed=len(set(t)-set(d['old'][1]))))
            data[name+'_'+route]=rows
    return data


def main(root,folder,out,seeds=nt.SEEDS,matched=False,anneal=False):
    nt.configure()
    out.mkdir(exist_ok=True,parents=True)
    x=nt.first(root,folder,'fit')
    pm=nt.mid(root,'fit',range(96))
    z=nt.reveal(root,'fit',range(96))
    y=nt.targets(root,'fit')
    fit=nt.features(x,pm,z)
    report=dict(steps=STEPS,train={},test={})
    n,h=(16,8) if matched else (8,5)
    if matched:
        report['training_constraints']=[n,h,4,772]
    for seed in seeds:
        models={'old':nt.read_pair(root,folder,seed)}
        modes=('uniform','optimal','adverse') if matched else ('uniform','optimal')
        for mode in (('anneal',) if anneal else modes):
            models[mode],report['train'][str(seed)+'-'+mode]=train(root,folder,out,seed,x,pm,z,y,fit,mode,n,h)
        with torch.no_grad():
            laws={k:nt.Law(fit,nt.score_matrices(p,x,pm,z,y)) for k,p in models.items()}
        for key in ('evaluation','external','replica'):
            data=evaluate(root,folder,key,models,laws,fit[1])
            report['test'][str(seed)+'-'+key]=data
    report['pooled']={k:nt.summarize(torch.tensor([r['mean'] for g in report['test'].values()
                                                  for r in g[k]])) for k in data}
    print(json.dumps(report,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    args=sys.argv[4:]
    matched='--matched' in args
    seeds=[int(a) for a in args if a not in ('--matched','--anneal')]
    main(*map(Path,sys.argv[1:4]),seeds or nt.SEEDS,matched=matched,anneal='--anneal' in args)
