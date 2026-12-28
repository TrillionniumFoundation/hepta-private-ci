"""Check TV robustness with LPs and the scalar solution with feasible perturbations."""
import numpy as np
from scipy.optimize import linprog
from test_forward import create
from balance_opt import Balance,require
from person_tv import radius
from text_limit import solve


def lp_radius(v):
    n=len(v)
    q=np.ones(n)/n
    eye=np.eye(n)
    a=np.vstack([np.c_[eye,-eye],np.c_[-eye,-eye],np.r_[v,np.zeros(n)]])
    r=linprog(np.r_[np.zeros(n),np.full(n,.5)],A_ub=a,b_ub=np.r_[q,-q,0.],
              A_eq=np.r_[np.ones(n),np.zeros(n)][None,:],b_eq=[1.],bounds=(0.,1.))
    require(r.success or r.status==2,'LP')
    return r.fun if r.success else None


def test():
    rng=np.random.default_rng(4458)
    vectors=[np.zeros(3),np.ones(5),np.arange(8),np.array([1.,1.,0.]),np.array([1.,0.,0.])]
    for n in (2,3,7,14,27):
        for _ in range(60):
            vectors.append(rng.normal(.5,1,n))
    for v in vectors:
        r=lp_radius(v)
        d=radius(v)
        require((r is None)==(d is None) and (r is None or abs(d-r)<1.e-10),'TV')
    cases=0
    gap=0.
    for mode in ('paired','blind','single'):
        for seed in range(18):
            q,w,_,g,d=create(seed)
            if seed%3==0:
                d[g==0,0,1]=0
                q=d@d.swapaxes(-1,-2)/7
            t=Balance(q,w,g,np.full(8,.15),mode,'open',0.)
            idx,pts,row=solve(t)
            x=t.anchor.copy()
            x[idx]=pts
            val=t.gains(x)[0]
            require(abs(val-row['value'])<1.e-12,'direct')
            for _ in range(20):
                y=t.repair_cone(rng.random(t.d))
                require(t.gains(y)[0]<=val+1.e-12,'upper')
            gap=max(gap,row['gap'])
            cases+=1
    require(gap<1.e-11,'text')
    print(len(vectors),cases,gap)


if __name__=='__main__':
    test()
