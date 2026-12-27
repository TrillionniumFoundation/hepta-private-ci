"""Post-hoc support audit of the frozen experiment. These are constructed, not sampled, outcomes."""
from hashlib import sha256
import json
import numpy as np

from splitrisk_offer import (BASE, G, GRID, N, S, SEED, U, ZERO, check, inputs, packed,
                             panel, rules, update)


def latent(n,seed,g):
    rng = np.random.Generator(np.random.PCG64(seed))
    def draw(b,s=1):
        return rng.integers(-b,b+1,size=(n,1,s),dtype=np.int64)
    mu = draw(22)
    nu = draw(22)
    base = draw(40,2)
    center = 512+draw(144,2)
    delta = draw(136,2)
    rng = np.random.Generator(np.random.PCG64(seed+100+g))
    mu += draw(4)
    nu += draw(4)
    group = np.arange(n).reshape(n,1,1)%4
    gamma = np.where(np.arange(n).reshape(n,1,1)%8<4,-0.125,0.125)
    return mu,nu,base,center,delta,group,gamma


def witnesses(n,seed,g):
    mu,nu,base,center,delta,group,gamma = latent(n,seed,g)
    ec = np.where(group<2,56,10)
    ed = np.where(group%2==0,56,10)
    shrink = lambda x,t:x-np.clip(x,-t,t)
    def support(x,w):
        return np.concatenate((x-w,shrink(x,w),x+w),axis=1)
    common = np.repeat(support(mu,ec),3,axis=1)
    contrast = np.tile(support(nu,ed),(1,3,1))
    check(np.all(abs(common-mu)<=ec) and np.all(abs(contrast-nu)<=ed))
    r = shrink(base,16)
    q = 512+shrink(center-512,60)
    d = shrink(delta,36)
    check(np.all(abs(r-base)<=16) and np.all(abs(q-center)<=60) and np.all(abs(d-delta)<=36))
    check(abs(r).max()<=24 and abs(q-512).max()<=84 and abs(d).max()<=100)
    sign = np.sign(GRID)
    p = (common+contrast*np.array([1,-1]))[:,None,:,:]-3*sign[None,:,None,:]
    check(abs(p).max()<=167)
    x = GRID[None,:,None,:]/S
    prob = (q[:,None,:,:]+d[:,None,:,:]*x)/1024
    reward = (r[:,None,:,:]+p*x)/1024
    check(prob.min()>=0 and prob.max()<=1 and abs(reward).max()<=0.25)
    v = np.zeros_like(reward)
    for _ in range(10):
        z = v[...,1:2]+prob*(v[...,0:1]-v[...,1:2])
        v = reward+z*(0.625+gamma[:,None,:,:]*z)
        check(abs(v).max()<=1)
    score = ((v[...,1]+0.5*(v[...,0]-v[...,1]))*U).round().astype(np.int64)
    loss = score[:,ZERO:ZERO+1,:]-score
    check(np.all(loss[:,ZERO,:]==0))
    group = group[:,0,0,None]
    relation = (sign[:,0]*sign[:,1])[None,:]
    moved = np.arange(len(GRID))[None,:]!=ZERO
    certified = moved & ((group==0) | ((group==1)&(relation>=0)) | ((group==2)&(relation<=0)))
    opposes = np.all((sign[None,:,None,:]==0) | (p*sign[None,:,None,:]<=-17),axis=-1)
    check(np.all(~certified | opposes.any(axis=2)))
    check(np.all(~certified | (opposes & (loss>=47)).any(axis=2)))
    return loss.max(2),certified


def count_by_group(mask):
    return [int(mask[i::4].sum()) for i in range(4)]


def audit(n=N,seed=SEED):
    x = np.full(n,ZERO,dtype=np.int64)
    j = np.full(n,BASE,dtype=np.int64)
    rows = []
    train = sha256()
    witness = sha256()
    for g in range(G):
        a = panel(inputs(n,seed,g,0),False)
        b = panel(inputs(n,seed,g,1),False)
        for arr in (a,b):
            train.update(packed(arr))
        x,j = update(*rules(a,b.sum(2),x),j,True)
        loss,known = witnesses(n,seed,g)
        witness.update(packed(loss))
        idx = np.arange(n),x
        danger = loss[idx]>0
        active = x!=ZERO
        check(np.all(~danger | active))
        check(np.all(~known[idx] | danger))
        check(np.all(danger[::4]==active[::4]))
        rows.append(dict(gen=g+1,nonzero=count_by_group(active),
                         covered=count_by_group(known[idx]),constructed=count_by_group(danger),
                         min_on_proved_set=int(loss[known].min()),
                         covered_grid=count_by_group(known),constructed_grid=count_by_group(loss>0),
                         rule_counts=np.bincount(j,minlength=9).tolist()))
    return dict(n=n,seed=seed,train=train.hexdigest(),witness=witness.hexdigest(),rows=rows)


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,allow_nan=False))
