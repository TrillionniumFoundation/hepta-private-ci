"""Exact integer interval for each score-order requirement under a shared index charge."""
import numpy as np
from ..student_teacher_headscale import run as old

z,c,r,m,check=old.z,old.c,old.r,old.m,old.check
C=c.CAP
REQUIRE=("strict","winners","both","exact")
FIELDS=("lower","upper","nearest")
CLOCKS=("round","scores","intervals","write","verify","intersection")


def raw(project,w):
    check(w.dtype==np.int64 and 340*int(abs(w).max())<1<<54)
    _,x,_,(i,j)=project
    scores=w@x.T
    return scores[:,i]-scores[:,j]


def labels(project,w,p):
    idx,x,shift,(i,j)=project
    step=shift[j]-shift[i]
    check((step>0).all() and (step<=6).all())
    check(340*int(abs(w).max())+6*int(abs(p).max())<1<<54)
    scores=w@x.T-shift*p[:,None]
    sign=np.sign(scores[:,i]-scores[:,j]).astype(np.int8)
    votes=np.c_[scores,np.full(len(scores),-(1<<60),np.int64)][:,idx].argmax(axis=2)
    pair_group=np.empty(len(x),np.int64)
    for k,ids in enumerate(idx):
        pair_group[ids[ids>=0]]=k
    chosen=votes[:,pair_group[i]]
    return sign,step,chosen==shift[i],chosen==shift[j],votes


def conflict(project,w,original,p):
    baseline=labels(project,w,np.zeros(len(w),np.int64))
    target=labels(project,original,p)
    contradiction=(baseline[0]*target[0])<0
    moved=baseline[-1]!=target[-1]
    return target,dict(opposite=int(contradiction.sum()),opposite_heads=int(contradiction.any(axis=1).sum()),
        winner_moves=int(moved.sum()),winner_heads=int(moved.any(axis=1).sum()))


def lower(req,mask):
    return np.max(req,where=mask,axis=1,initial=0)


def upper(req,mask):
    return np.min(req,where=mask,axis=1,initial=C)


def allowed(h,target):
    sign,g,left,right,_=target
    minus=(-h-1)//g
    floor=(-h)//g
    ceil=-(h//g)
    l1=lower(floor+1,sign>0)
    h1=upper(minus,sign<0)
    l2=lower(ceil,left)
    h2=upper(minus,right)
    l3=np.maximum(l1,l2)
    h3=np.minimum(h1,h2)
    l4=np.maximum(l1,lower(ceil,sign==0))
    h4=np.minimum(h1,upper(floor,sign==0))
    return np.stack([np.stack(pair,axis=1) for pair in ((l1,h1),(l2,h2),(l3,h3),(l4,h4))],axis=1)


def install(bounds,p,fit):
    lo,hi=bounds.transpose(2,0,1)
    nearest=np.where((lo<=hi)&fit[:,None],np.clip(p[:,None],lo,hi),-1)
    return np.concatenate((bounds,nearest[:,:,None]),axis=2)


def holds(h,target,p):
    sign,g,left,right,_=target
    gap=h+g*p[:,None]
    match=np.sign(gap)==sign
    strict=(match|(sign==0)).all(axis=1)
    winners=(((gap>=0)|~left)&((gap<0)|~right)).all(axis=1)
    return np.stack([strict,winners,strict&winners,match.all(axis=1)],axis=1)


def certify(data,h,target,p,fit):
    frozen=holds(h,target,p)
    for k in range(len(REQUIRE)):
        left,right,nearest=data[:,k].T
        ok=nearest>=0
        check(np.array_equal(ok,fit&(left<=right)))
        if ok.any():
            valid=holds(h,target,np.maximum(0,nearest))
            check(valid[ok,k].all() and nearest[ok].max()<=C)
        check(np.array_equal((left<=p)&(p<=right),frozen[:,k]))


def interval(lo,hi):
    return [int(lo.max()),int(hi.min())]


def stats(block,p,fit):
    lo,hi,near=block.T
    valid=near>=0
    size=abs(near[valid]-p[valid])
    signed=near[valid]-p[valid]
    return dict(ok=int(valid.sum()),unchanged=int((near==p).sum()),pure=int((valid&(lo==0)).sum()),
        plus_one=int((valid&(lo<=p+1)&(p+1<=hi)).sum()),moved=int((size>0).sum()),
        minimum=int(signed.min()) if len(signed) else None,maximum=int(signed.max()) if len(signed) else None,
        l1=int(size.sum()),maximum_abs=int(size.max()) if len(size) else None,
        common=interval(lo-p,hi-p) if fit.all() else None)


def common(one,two):
    a,b=one["common"],two["common"]
    return None if a is None or b is None else [max(a[0],b[0]),min(a[1],b[1])]
