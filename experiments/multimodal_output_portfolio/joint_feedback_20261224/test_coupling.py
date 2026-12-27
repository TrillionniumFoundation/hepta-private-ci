from itertools import permutations,product
import math
import numpy as np
from action_metrics import require
from coupling import assign,infer,model_score,gain,best,run


def test():
    rng=np.random.default_rng(317)
    e=d=0.
    cases=0
    for _ in range(8):
        for n in (1,2,3,4,5):
            for m in (n,n+1):
                cost=rng.integers(-6,5,size=(n,m))
                least=min(cost[np.arange(n),list(p)].sum() for p in permutations(range(m),n))
                require(least==cost[np.arange(n),assign(cost)].sum(),'assignment')
            t=rng.integers(0,3,n)
            q=rng.dirichlet(np.ones(n))
            for eta in (.02,1.,2.,5.,9.):
                x,z=best(q,t,eta)
                optimum=max(model_score((a,*p),q,t,eta) for a in set(t)
                      for p in product(range(n),repeat=3))
                e=max(e,abs(optimum-z),abs(z-model_score(x,q,t,eta)))
                cases+=1
    # Every binary pattern obeys the asymmetric affine bound exactly on support.
    lo,hi=1.91961,1.91962
    for eta in (.01,.5,1.,lo):
        g=gain(eta)
        for h in product((0,1),repeat=4):
            delta=g[1]*h[0]+(g[4]-g[1])*sum(h[1:])/3-g[sum(h)]
            d=min(d,delta)
    require(e<1e-12 and d>=-1e-13,'optimum')
    for eta,sign in ((lo,-1),(hi,1),(3.,1)):
        g=gain(eta)
        require(sign*(4*g[1]-g[4])>0,'dispersion')
    # Repeated descriptions allow different deterministic optima, even at unit risk.
    q=np.array([.01]*30+[.06]*11+[.04])
    t=np.array([0]*30+list(range(1,13)))
    sol,z=best(q,t)
    single=max(model_score((int(tag),i,i,i),q,t,1.) for i,tag in enumerate(t))
    require(single<z-.01 and len(set(sol[1:]))==3,'duplicates')
    n,k=8,9
    keys=rng.normal(size=(4,k,16))
    y=rng.integers(0,k-1,(n,4))
    y[:,0]%=5
    m=np.ones((n,4,k),dtype=bool)
    m[:,0,5:]=False
    m[:,1:,-1]=False
    x=rng.normal(size=(n,4,16))
    paired=np.stack([np.arange(k-1)%5,*[np.arange(k-1)]*3],1)
    matched=np.stack([paired]*n)
    for j in range(n):
        y[j]=paired[j]
    a,b=(run(keys,m,x,y,np.ones(n)/n,matched,cond) for cond in [False,True])
    require(b['upper_distance']<1e-13,'tight')
    print(dict(bayes=cases,error=e,lower=d,common=single,allocation=z))


if __name__=='__main__':
    test()
