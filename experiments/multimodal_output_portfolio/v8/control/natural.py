"""Fit a discrete conditional law on v7 FIT. Evaluate only on the prior exploratory v7 cohorts."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"v7"))
from prefix_train import first, reveal, targets, configure, select_rows, SEEDS, GAMMA
from portfolio import read_pair, proposal, visible, public_order, loss, all_masks, entropy, summarize
from feedback import mid
from tile_policy import complete
from recourse import TILES, solve, conditional_choices, late_actions


def features(x,pm,z):
    f,im,e=x
    return (visible(f,e).numpy(),entropy(pm).numpy(),
            (z[1]-im).flatten(1).abs().mean(1).numpy())


def score_matrices(pair,x,pm,z,y):
    a=proposal(pair[0],x)
    s,_=pair[0].init(x[0],x[2])
    t=pair[0].emit(s,x[1],pm,1)[0]
    b=complete(pair[1],z)
    return loss(a,y),loss((t,*a[1:]),y),all_masks(a,b,y)[:,1::2,:]


class Law:
    def __init__(self,fit,scores):
        self.h,u,v=fit
        self.cut=np.median(u),np.median(v)
        self.b,self.c=self.bin(u,v)
        self.sigma=np.maximum(self.h.std(0),1.e-5)
        self.a,self.m,self.l=[s[...,0].numpy() for s in scores]
        assert min(np.sum((self.b==i)&(self.c==j)) for i in range(2) for j in range(2))>0

    def bin(self,u,v):
        return (u>self.cut[0]).astype(int),(v>self.cut[1]).astype(int)

    def table(self,h):
        d=((h[:,None,:]-self.h)/self.sigma)**2
        r=-.5*(d[:,:,:4].mean(2)+.25*d[:,:,4:].mean(2))
        w=np.exp(r-r.max(1,keepdims=True))
        w=.95*w/w.sum(1,keepdims=True)+.05/len(self.h)
        n=len(w)
        m,q=np.empty((n,2)),np.empty((n,2))
        l=np.empty((n,2,2,8))
        for i in range(2):
            cond=w*(self.b==i)
            cond/=cond.sum(1,keepdims=True)
            m[:,i]=cond@self.m
            q[:,i]=cond@self.c
            for j in range(2):
                leaf=cond*(self.c==j)
                l[:,i,j]=(leaf/leaf.sum(1,keepdims=True))@self.l
        return w@self.a,m,l,w@self.b,q


def price_guess(table):
    # Search a bounded box. Each pair is a valid lower bound even if not dual-optimal.
    e,m,l,p,q=table
    def maximize(fn,lo,hi):
        for _ in range(21):
            a,b=(2*lo+hi)/3,(lo+2*hi)/3
            if fn(a)[0]<fn(b)[0]:
                lo=a
            else:
                hi=b
        return max([fn(lo),fn(hi),fn((lo+hi)/2)],key=lambda v:v[0])
    def outer(mu):
        a=(l+mu*TILES).min(3)
        u=a[:,:,0]+q*(a[:,:,1]-a[:,:,0])
        def inner(lam):
            v=np.minimum(m,u+lam)
            g=v[:,0]+p*(v[:,1]-v[:,0])-e
            s=np.sort(np.argsort(g,kind='stable')[:8])
            return e.sum()+g[s].sum()-4*lam-772*mu,s,m-u
        b=m-u
        return maximize(inner,b.min(),b.max())
    return maximize(outer,0.,np.ptp(l,axis=3).max()/16.)


def top(s,score,k):
    return np.sort(s[np.argsort(-score,kind='stable')[:k]])


def decisions(law,h,read_middle,read_late):
    tab=law.table(h)
    plan=solve(*tab)
    low,cheap,price=price_guess(tab)
    assert low<=plan['value']+1.e-7
    usual=top(np.arange(16),-h[:,1],8)
    measures=[low,plan['value'],plan['static']]
    choices={}
    for k,s in [('optimal',plan['S']),('committed',plan['fixed_S']),('priced',cheap),
                ('entropy',usual),('binary',usual),('hybrid',plan['S'])]:
        u=read_middle(s)
        b=(u>law.cut[0]).astype(int)
        if k=='committed':
            t=plan['fixed_T']
        elif k=='priced':
            t=top(s,price[s,b],4)
        elif k in ('entropy','hybrid'):
            t=top(s,u,4)
        else:
            t=conditional_choices(plan['T_table'],16,s,b[None,:])[0][0]
        assert set(t)<=set(s) and len(set(s))==8 and len(set(t))==4
        b4=b[np.searchsorted(s,t)]
        c=(read_late(t)>law.cut[1]).astype(int)
        mask=late_actions(tab[2][t,b4,c],772)
        choices[k]=(s,t,mask)
    return measures,choices


def group(root,key,x):
    who=np.asarray([r['speaker'] for r,_ in select_rows(root,key)])
    for sp in sorted(set(who)):
        ids=np.flatnonzero(who==sp)
        ids=ids[public_order(x[0][ids],True).numpy()]
        for panel in ids.reshape(-1,16):
            yield sp,panel


def evaluate(root,folder,key,law,pair):
    x=first(root,folder,key)
    z=reveal(root,key,range(len(x[0])))
    pm=mid(root,key,range(len(x[0])))
    h,u,v=features(x,pm,z)
    plans=[]
    for sp,ix in group(root,key,x):
        est,d=decisions(law,h[ix],lambda s:u[ix[s]],lambda t:v[ix[t]])
        plans.append((sp,ix,est,d))
    # Score only after every policy has selected all actions.
    a,m,l=score_matrices(pair,x,pm,z,targets(root,key))
    rows=[]
    for sp,ix,est,choices in plans:
        row=dict(speaker=sp,model=est,observed={})
        for k,(s,t,mask) in choices.items():
            y=a[ix].clone()
            y[s]=m[ix[s]]
            y[t]=l[ix[t],mask]
            row['observed'][k]=dict(mean=y.mean(0).tolist(),tiles=int(TILES[mask].sum()),
                   early_diff=int(len(set(s)-set(choices['optimal'][0]))),
                   late_diff=int(len(set(t)-set(choices['optimal'][1]))))
        rows.append(row)
    return rows


@torch.inference_mode()
def main(root,folder):
    configure()
    x=first(root,folder,'fit')
    pm=mid(root,'fit',range(96))
    z=reveal(root,'fit',range(96))
    report={'gamma':GAMMA,'seeds':SEEDS,'cohorts':{}}
    pooled=[]
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        law=Law(features(x,pm,z),score_matrices(pair,x,pm,z,targets(root,'fit')))
        report['cuts']=law.cut
        for key in ('evaluation','external','replica'):
            rows=evaluate(root,folder,key,law,pair)
            report['cohorts'][f'{seed}-{key}']=rows
            pooled.extend(rows)
    report['pooled']={k:summarize(torch.tensor([r['observed'][k]['mean'] for r in pooled]))
                      for k in pooled[0]['observed']}
    report['model_risks']=(np.log(np.mean([r['model'] for r in pooled],0)/16)/GAMMA).tolist()
    print(json.dumps(report,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
