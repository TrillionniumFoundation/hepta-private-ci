"""Order sensitivity and stronger competing precommitments for the sparse policy."""
import numpy as np
import torch
import json
from pathlib import Path
import sys
from portfolio import (read_pair,public_order,first,targets,entropy,configure,select_rows,
                       SEEDS,estimate,visible,loss,summarize,reveal)
from feedback import rank,mid,train_gains
from hybrid import train_tiles,continue_sparse
from prefix import SETS_V7


def compare_order(root,folder,key,pair,params,pre,post):
    x=first(root,folder,key)
    sub,_,_,n=SETS_V7[key]
    rows=[r for r,c in select_rows(root,key)]
    who=np.array([r['speaker'] for r in rows])
    ids=[]
    for speaker in sorted(set(who)):
        a=torch.tensor(np.where(who==speaker)[0])
        ids.extend(a[public_order(x[0][a],True)].tolist())
    o=torch.tensor(ids)
    f,e=x[0][o],x[2][o]
    u=1-e.max(1).values
    buy=rank(u,torch.ones(n,dtype=torch.bool),8)
    idx=o[buy]
    gap=e.topk(2,1).values
    scores={'pre':entropy(e),'pre_max':u, 'pre_margin':gap[:,1]-gap[:,0],
            'pre_confident':-u, 'pre_public_order':torch.zeros(n),
            'pre_ridge':estimate(pre,visible(f,e))}
    plans={k:rank(v,buy,4) for k,v in scores.items()}
    for digits in (2,4,6):
        plans['pre_'+str(digits)]=rank((scores['pre']*(10**digits)).round(),buy,4)
    m=mid(root,key,idx.tolist())
    pm=torch.zeros_like(e)
    pm[buy]=m
    probs=entropy(pm)
    from feedback import after
    post_value=torch.zeros(n)
    post_value[buy]=estimate(post,after(f[buy],e[buy],m))
    plans['post']=rank(probs,buy,4)
    plans['post_max']=rank(1-pm.max(1).values,buy,4)
    plans['post_ridge']=rank(post_value,buy,4)
    for digits in (2,4,6):
        plans['post_'+str(digits)]=rank((probs*(10**digits)).round(),buy,4)
    payload={}
    for name,plan in plans.items():
        j=o[plan]
        l=reveal(root,key,j.tolist())[3]
        payload[name]=continue_sparse(pair,params,root,sub,rows,x,idx,j,m,l)
    y=targets(root,key)
    out={}
    for name,(value,account) in payload.items():
        v=loss(value,y)
        out[name]=dict(summary=summarize(v),changed=int((plans[name]!=plans[name.split('_')[0]]).sum()),
                       total=sum(account['extra_head_macs']))
    return out


@torch.no_grad()
def main(root,folder):
    configure()
    out={}
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        params,_=train_tiles(root,folder,pair)
        pre,post=train_gains(root,folder,pair[0])
        out[seed]={k:compare_order(root,folder,k,pair,params,pre,post)
                   for k in ('evaluation','external','replica')}
    print(json.dumps(out,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main(*map(Path,sys.argv[1:]))
