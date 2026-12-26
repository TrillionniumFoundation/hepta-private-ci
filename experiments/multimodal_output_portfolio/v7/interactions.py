"""Ablate the value of joint mask gains at the same information and capacity."""
from pathlib import Path
from math import factorial
import sys
import json
import torch
import numpy as np
from tile_policy import (inputs,train_tiles,proposal,restrict,complete,estimate,targets,
                         all_masks,loss,summarize,read_pair,configure,SEEDS,batches,COST)


def attributed(g):
    # g row is the expected improvement for every coalition relative to mask 0.
    assert np.allclose(g[:,0],0)
    phi=np.zeros((len(g),4))
    for m in range(15):
        r=m.bit_count()
        for j in range(4):
            b=1<<j
            if not m&b:
                phi[:,j]+=factorial(r)*factorial(3-r)/24*(g[:,m|b]-g[:,m])
    assert np.max(np.abs(phi.sum(1)-g[:,15]))<1e-10
    return phi


def additive(g):
    single=g[:,[1,2,4,8]]
    bits=(np.arange(16)[:,None] & np.array([1,2,4,8]))>0
    return single@bits.T


def constrained(g):
    valid=g.copy()
    valid[:,::2]=-(1+32*np.abs(g).max())
    return batches(valid)


def measure(root,folder,key,pair,fit):
    x,z,o,idx,h=inputs(root,folder,key,pair)
    g=estimate(fit,h).numpy()
    chosen={k:constrained(v) for k,v in [('joint',g),('singleton',additive(g))]}
    pred=proposal(pair[0],x)
    ref=targets(root,key)
    y=restrict(ref,o)
    base=loss(pred,y)
    scores=all_masks(restrict(pred,idx),complete(pair[1],z),restrict(y,idx))
    r=(scores[:,[0],0]-scores[:,:,0]).numpy()
    phi=attributed(r)
    # Only the following two controls can see held-out outcomes.
    chosen.update(oracle_joint=constrained(r),oracle_singleton=constrained(additive(r)))
    result={}
    for name,m in chosen.items():
        w=base.clone()
        w[idx]=scores[np.arange(len(m)),m]
        result[name]=dict(quality=summarize(w),cost=int(COST[m].sum()),
                          changed=int((chosen['joint']!=m).sum()),
                          counts=np.bincount(m,minlength=16).tolist())
    return dict(arms=result,shapley_mean=phi.mean(0).tolist(),
                full_mean=r[:,15].mean().item(),
                abs_interaction_mean=float(abs(r[:,15]-additive(r)[:,15]).mean()),
                cross_visual_mean=float((r[:,12]-r[:,4]-r[:,8]).mean()))


@torch.no_grad()
def study(root,folder):
    configure()
    out={}
    for seed in SEEDS:
        pair=read_pair(root,folder,seed)
        params,_=train_tiles(root,folder,pair)
        out[seed]={k:measure(root,folder,k,pair,params) for k in ('evaluation','external','replica')}
    print(json.dumps(out,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    study(*map(Path,sys.argv[1:]))
