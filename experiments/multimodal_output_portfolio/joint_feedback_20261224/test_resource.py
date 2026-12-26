"""Independent enumeration, strong-dual residual, filtration and derivative checks."""
import math
import numpy as np
from resource_opt import Problem,C,RISKS,recursive,quadratic,require


def check():
    rng=np.random.default_rng(884401)
    n=13
    last=np.arange(n)%4
    first=last//2
    u=rng.normal(size=n)
    w=rng.dirichlet(np.ones(n))
    direction=rng.normal(size=n)
    err=0.
    trials=0
    for k in RISKS:
        eta=RISKS[k]
        v,g=recursive(u,w,first,last,eta)
        def direct(ids,depth):
            prob=w[ids].sum()
            def combine(pairs):
                if eta[depth]==0.:
                    return sum(a*b for a,b in pairs)/prob
                return -math.log(sum(a*math.exp(-eta[depth]*b) for a,b in pairs)/prob)/eta[depth]
            if depth==2:
                return combine(zip(w[ids],u[ids]))
            flags=(first,last)[depth]
            children=[ids[flags[ids]==j] for j in set(flags[ids])]
            return combine([(w[j].sum(),direct(j,depth+1)) for j in children])
        require(abs(direct(np.arange(n),0)-v)<1e-12,'conditional law')
        eps=1e-5
        fd=sum(s*recursive(u+eps*s*direction,w,first,last,eta)[0] for s in (1.,-1.))/(2*eps)
        err=max(err,abs(fd-g@direction))
        for _ in range(50):
            y=rng.normal(size=n)
            require(recursive(y,w,first,last,eta)[0]<=v+g@(y-u)+1e-12,'CE upper support')
            trials+=1
    require(err<1e-9,'pullback')
    data=[rng.uniform(size=(4,4,n,7)) for _ in range(3)]
    gap=0.
    for d in data:
        gram=np.stack([quadratic(*inputs) for inputs in d],1)
        for mode in ('single','preset','feedback'):
            for risk in RISKS:
                p=Problem(gram,w,first,last,mode,16,risk,.25)
                x=p.project(rng.random(p.d))
                m=p.map@x
                q,_=p.quality(x)
                explicit=[]
                for i,(origin,l,r,y) in enumerate(d):
                    a,b=m[:,i].T
                    z=origin+(l-origin)*a[:,None]+(r-origin)*b[:,None]
                    explicit.append(1.-((z-y)**2).mean(-1))
                require(abs(q-np.stack(explicit,1)).max()<2e-15,'full vectors')
                require(abs(p.cost@x-(m.sum(2)@C)).max()<1e-12,'price')
                upper,_,v=p.support(x)
                sol,info=p.fit()
                require(info['value']>=v-1e-8 and info['value']<=v+upper+1e-9,'upper')
                gap=max(gap,info['gap'])
                if mode=='feedback':
                    # Keep a fixed while solving for all second-stage histories.
                    p.lower[:8]=x[:8]
                    p.upper[:8]=x[:8]
                    locked,r=p.fit()
                    require(np.array_equal(locked[:8],x[:8]),'commitment')
                    require(v-1e-8<=r['value']<=info['value']+info['gap']+1e-9,'nested')
                    gap=max(gap,r['gap'])
    require(gap<2e-7,'solver')
    # One useful direction, squared loss (1-a)^2. Three exact other outputs
    # give the first head weight 5/8 whenever a<1.
    g=np.zeros((1,4,3,3))
    g[0,0]=np.outer([1.,0.,-1.],[1.,0.,-1.])
    for cap in (1,2,4,8):
        p=Problem(g,np.ones(1),[0],[0],'single',cap,'fixed')
        x,d=p.fit()
        answer=min(cap/4.,1.-(4/256)/(2*5/8))
        optimum=1-(5/8)*(1.-answer)**2-4*answer/256
        require(abs(x[0]-answer)<1e-6 and abs(d['value']-optimum)<1e-10,'one-dimensional')
        require(d['value']+d['gap']>=optimum-1e-12,'analytic support')
    print('support',trials,'derivative',err,'max support gap',gap)


if __name__=='__main__':
    check()
