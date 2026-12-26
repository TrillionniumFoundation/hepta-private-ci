"""Offline all-seed check of the combined policy, including the weakest order margin."""
import json
from pathlib import Path
import sys
import numpy as np
import torch
from prefix import SETS_V7
from portfolio import (first,read_pair,public_order,entropy,configure,targets,reveal,select_rows,
                       SEEDS,loss,summarize)
from feedback import rank,mid
from hybrid import continue_sparse,train_tiles


def edge(score,buy):
    ranks=score.masked_fill(~buy,-torch.inf).view(-1,16).sort(dim=1,descending=True).values
    return float((ranks[:,3]-ranks[:,4]).min())


def cohort(root,folder,key,pair,params):
    x=first(root,folder,key)
    sub,_,_,n=SETS_V7[key]
    rows=[r for r,c in select_rows(root,key)]
    who=np.array([r['speaker'] for r in rows])
    order=[]
    for sp in sorted(set(who)):
        ids=torch.tensor(np.where(who==sp)[0])
        order.extend(ids[public_order(x[0][ids],True)].tolist())
    o=torch.tensor(order)
    buy=rank(1-x[2][o].max(1).values,torch.ones(n,dtype=torch.bool),8)
    idx=o[buy]
    s=entropy(x[2][o])
    first_plan=rank(s,buy,4)
    m=mid(root,key,idx.tolist())
    z=torch.zeros(n)
    z[buy]=entropy(m)
    second_plan=rank(z,buy,4)
    frozen={}
    for k,plan in [('pre',first_plan),('post',second_plan)]:
        j=o[plan]
        l=reveal(root,key,j.tolist())[3]
        frozen[k]=continue_sparse(pair,params,root,sub,rows,x,idx,j,m,l)
    y=targets(root,key)
    report={}
    for k,(out,account) in frozen.items():
        r=loss(out,y)
        report[k]=dict(**account,expected=summarize(r),moments=[
            round(r[who==p,0].mean().item(),10) for p in sorted(set(who))],
            min_margin=edge(s if k=='pre' else z,buy))
    return report


@torch.no_grad()
def main(root,folder):
    configure()
    data={}
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        params,_=train_tiles(root,folder,pair)
        data[seed]={k:cohort(root,folder,k,pair,params) for k in ('evaluation','external','replica')}
    print(json.dumps(data,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main(*map(Path,sys.argv[1:]))
