"""Independent recursive evaluation on different refinements and changing population weights."""
from types import SimpleNamespace
import numpy as np
from optional_motion import Price,U,BASE
from filtration_math import Geometry,prices,lower,require
from filtration_lp import solve,Q


def check():
    rng=np.random.default_rng(82015)
    n=72
    g=np.repeat(np.arange(4),18)
    coarse=np.arange(n)%3
    fine=2*coarse+(np.arange(n)//6)%2
    joint=2*coarse+(np.arange(n)//3)%2
    leaf=2*joint+(np.arange(n)//6)%2
    zero=np.zeros(n,dtype=int)
    s=SimpleNamespace(g=[zero,zero,coarse,joint],r=[zero,zero,fine,leaf],
                      bit=np.column_stack([zero,1-zero,(coarse==1)*1,(coarse==0)*1]))
    # Same payoffs and no fee. Splitting can either help or hurt.
    yy=np.zeros((2,1,n,4))
    yy[:,:,:,3]=np.where(leaf%2,.9,-.4)
    mark=Price(s,yy,np.ones(n)/n,"recursive")
    u=mark.pool(mark.blank)-mark.close
    require(u[0,0]>0. and u[0,1]<0. and abs(u[0,2])<1.e-12,"sign switch")
    geo=Geometry(s,g)
    worst=1.e9
    calls=0
    for _ in range(6):
        y=rng.normal(.2,1.2,size=(2,1,n,4))
        y[1,:,:,:2]=y[0,:,:,:2]
        mask=rng.uniform(size=(1,6))>.4
        perm=[0,1,0]
        fees=[0.,.01,.4]
        rows=[prices(geo,y[:,0],mask[0],f,ref) for f,ref in zip(fees,perm)]
        ref=np.eye(3)[perm][:,None,:].repeat(3,axis=1)
        ticks,hard,stats=solve(geo,rows,ref)
        require(stats["upper"]-stats["primal"]<1.e-8,"LP slack")
        for alpha in [*np.eye(4),*rng.dirichlet(np.ones(4),16)]:
            q=Price(s,y,alpha[g]/18,"recursive")
            root=lambda a:U(q.root_value("gate",a),BASE)[0]
            for j,f in enumerate(fees):
                a,b=q.choices(f)
                opts=np.stack([q.close,q.pool(b),q.pool(np.where(mask,b,a))],2)
                base=root(opts[:,:,perm[j]])
                for w in [rng.dirichlet(np.ones(3),3),ticks[j]/Q,hard[j]]:
                    v=root((opts*w).sum(2))-base
                    gap=v-lower(geo,rows[j],w)@alpha
                    worst=min(worst,float(gap))
                    calls+=1
    require(worst>=-1.e-11,"uniform")
    print("split",u.tolist(),"bounds",calls,"min slack",worst)


if __name__=="__main__":
    check()
