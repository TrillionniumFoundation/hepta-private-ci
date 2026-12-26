"""Compare the common-output bound to direct recomputation on completed populations."""

import json
import math
import numpy as np

import omission
import outcome_table as ref
import paired_loss as p


def example(rng,seeds,width):
    n=rng.integers(0,250,(4,4))
    n[0,0]=0
    true=np.exp(-4*rng.random((seeds,4,4,width)))
    def policy():
        k=rng.dirichlet(np.ones(width),size=(seeds,4,4))
        k*=np.exp(rng.integers(3,size=k.shape)/32)
        return (1-(true*k).sum(-1))*n/4,k
    return n,policy(),policy()


def assess(rng,n,left,right,m,iterations):
    grid=omission.layout(m)
    new=p.paired(n,left,right,grid)
    old=omission.interval(*[
        omission.envelope(n,total,kernel.sum(-1),grid)
        for total,kernel in (left,right)
    ],grid)
    if new[0]<old[0]-1e-13 or new[1]>old[1]+1e-13:
        raise AssertionError(("looser",new,old))
    reverse=p.paired(n,right,left,grid)
    if abs(new[0]+reverse[1])>2e-14 or abs(new[1]+reverse[0])>2e-14:
        raise ArithmeticError("swap")
    if p.paired(n,left,left,grid)!=[0.,0.]:
        raise ArithmeticError("alias")
    s=len(left[0])
    for i in range(iterations):
        missing=np.zeros_like(n)
        for z,a,b in zip(rng.integers(4,size=m),rng.integers(2,size=m),
                         rng.integers(2,size=m),strict=True):
            missing[a,z]+=1
            missing[b+2,z]+=1
        if i%3==0:
            choices=rng.integers(2,size=left[1].shape)
        else:
            choices=rng.random(left[1].shape)
        joint=np.exp(-4*choices)
        f=np.tile((n+missing).reshape(1,16),(s,1))
        j=[]
        for mass,k in (left,right):
            completed=mass+missing*(1-(joint*k).sum(-1))/4
            j.append(ref.risk(f,completed.reshape(s,16)).mean())
        if not new[0]-1e-13<=j[0]-j[1]<=new[1]+1e-13:
            raise ArithmeticError(("missed",new,j))
    return dict(relaxed=old,common=new)


def corners(rng):
    # One coefficient per signal. Compare one-root intervals against all 3^4 grid values.
    n=rng.integers(1,120,size=(1,4))
    x=rng.integers(0,18,size=(1,4))
    h=rng.uniform(math.exp(-4),1,(1,4))
    def sample():
        k=np.exp(rng.uniform(0,2/32,(1,4)))
        return p.Root(n*(1-k*h)/4,k[...,None])
    a,b=sample(),sample()
    lo,hi=p.extremes(n,x,a,b)[0]
    vectors=np.indices((3,)*4).reshape(4,-1).T
    moments=np.exp(-2*vectors)
    values=[]
    for arm in (a,b):
        s=arm.fixed+x*(1-arm.coefficients[...,0]*moments)/4
        inner=(s-s*s/(n+x)).sum(1)
        values.append(inner-inner**2/(n+x).sum())
    delta=values[0]-values[1]
    if delta.min()<lo-1e-11 or delta.max()>hi+1e-11:
        raise ArithmeticError("direct corners")
    return bool(abs(lo-delta.min())<1e-11 and abs(hi-delta.max())<1e-11)


def run():
    rng=np.random.default_rng(389513)
    tight=sum(corners(rng) for _ in range(300))
    for i in range(30):
        assess(rng,*example(rng,1+i%3,4+i%5),i%5,100)
    full=[assess(rng,*example(rng,3,width),17,500) for width in (4,25)]
    print(json.dumps(dict(
        root_cases=300,root_witnesses=300*81,grid_endpoints_attained=tight,
        joint_cases=32,completions=4000,simulated=full,
    )))


if __name__=="__main__":
    run()
