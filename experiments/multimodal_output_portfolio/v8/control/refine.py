"""Exploratory experiment on old GRID. Resolve the posterior *after* the first purchase."""
from pathlib import Path
import json
import sys
import numpy as np
import torch
import natural as nt
from recourse import (bits, TILES, solve, second_table, conditional_choices,
                      product_prob, late_actions)


def refine(law,raw_u,h,u):
    b=(u>law.cut[0]).astype(int)
    cut=np.quantile(raw_u,[.25,.75])
    j=(u>cut[b]).astype(int)
    fit_j=(raw_u>cut[law.b]).astype(int)
    d=((h[:,None,:]-law.h)/law.sigma)**2
    r=-.5*(d[:,:,:4].mean(2)+.25*d[:,:,4:].mean(2))
    w=np.exp(r-r.max(1,keepdims=True))
    w=.95*w/w.sum(1,keepdims=True)+.05/len(law.h)
    w*=law.b==b[:,None]
    w/=w.sum(1,keepdims=True)
    m=np.empty((8,2))
    q=np.empty((8,2))
    l=np.empty((8,2,2,8))
    for z in (0,1):
        a=w*(fit_j==z)
        a/=a.sum(1,keepdims=True)
        m[:,z]=a@law.m
        q[:,z]=a@law.c
        for c in (0,1):
            leaf=a*(law.c==c)
            l[:,z,c]=np.divide(leaf@law.l,leaf.sum(1,keepdims=True),
                     out=np.zeros((8,8)),where=leaf.sum(1,keepdims=True)>0)
    return b,j,m,l,w@fit_j,q


def plan(law,raw_u,h,read_middle,read_late):
    tab=law.table(h)
    sol=solve(*tab)
    s=sol['S']
    u=read_middle(s)
    b,j,m,l,p,q=refine(law,raw_u,h[s],u)
    # Verify that marginalising the refined law recovers the old model.
    prob=np.stack((1-p,p),axis=1)
    assert np.allclose((m*prob).sum(1),tab[1][s,b],atol=1e-10,rtol=0)
    assert np.allclose((q*prob).sum(1),tab[4][s,b],atol=1e-10,rtol=0)
    for c in (0,1):
        z=prob*(q if c else 1-q)
        assert np.allclose((l[:,:,c]*z[:,:,None]).sum(1),tab[2][s,b,c]*z.sum(1,keepdims=True),
                           atol=1e-10,rtol=0)
    old,v=conditional_choices(sol['T_table'],16,s,b[None,:])
    table=second_table(m,l,q,772)
    ts,new=conditional_choices(table,8,np.arange(8),bits(8))
    lift=float(new@product_prob(p)-v[0])
    assert lift>=-1.e-10
    orig=np.searchsorted(s,old[0])
    opt=ts[j@(1<<np.arange(8))]
    rank=nt.top(np.arange(8),u,4)
    # Preserve the coarse tie rule. Finer bins and continuous entropy
    # change only which four to revisit unless explicitly updating masks.
    candidates={'bit':orig,'quartile':opt,'rank':rank}
    for k in (2,4,8,16,32):
        code=np.searchsorted(np.quantile(raw_u,np.arange(1,k)/k),u,side='left')
        candidates['rank'+str(k)]=nt.top(np.arange(8),code,4)
    choices={}
    for k,t in candidates.items():
        c=(read_late(s[t])>law.cut[1]).astype(int)
        for fine in (False,True) if k in ('bit','rank','quartile') else (False,):
            scores=l[t,j[t],c] if fine else tab[2][s[t],b[t],c]
            mask=late_actions(scores,772)
            assert TILES[mask].sum()<=772
            choices[k+('_newmask' if fine else '')]=(s,s[t],mask)
    return lift,choices


@torch.inference_mode()
def main(root,folder):
    nt.configure()
    x0=nt.first(root,folder,'fit')
    p0=nt.mid(root,'fit',range(96))
    z0=nt.reveal(root,'fit',range(96))
    fit=nt.features(x0,p0,z0)
    rows=[]
    vals={}
    for seed in nt.SEEDS:
        pair=nt.read_pair(root,folder,seed)
        law=nt.Law(fit,nt.score_matrices(pair,x0,p0,z0,nt.targets(root,'fit')))
        for key in ('evaluation','external','replica'):
            x=nt.first(root,folder,key)
            z=nt.reveal(root,key,range(len(x[0])))
            pm=nt.mid(root,key,range(len(x[0])))
            h,u,v=nt.features(x,pm,z)
            plans=[(sp,ix,*plan(law,fit[1],h[ix],lambda t:u[ix[t]],lambda t:v[ix[t]]))
                   for sp,ix in nt.group(root,key,x)]
            a,m,l=nt.score_matrices(pair,x,pm,z,nt.targets(root,key))
            for sp,ix,lift,choices in plans:
                q={}
                for k,(s,t,mask) in choices.items():
                    y=a[ix].clone()
                    y[s]=m[ix[s]]
                    y[t]=l[ix[t],mask]
                    vals.setdefault(k,[]).append(y)
                    q[k]=[float(y[:,0].mean()),len(set(t)-set(choices['bit'][1]))]
                rows.append(dict(seed=seed,speaker=sp,cohort=key,model_gain=lift,mean=q))
    out=dict(rows=rows,pooled={k:nt.summarize(torch.cat(v)) for k,v in vals.items()})
    print(json.dumps(out,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
