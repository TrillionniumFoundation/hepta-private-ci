"""Check every tick, including parity and many simultaneous jumps, in small books."""
import numpy as np
from tick_math import check,settlement,events,search


def test():
    rng=np.random.default_rng(201)
    total=pruned=0
    for n in (1,2,3,4,5,10,31,64,128,256):
        for _ in range(25):
            a,b=rng.integers(-64,65,(2,5,20))
            a[0]=0
            b[2,:8]=a[2,:8]
            p=rng.integers(0,2,a.shape)
            w=rng.uniform(.1,3.,5)/1.e6
            vals=[]
            steps=np.arange(n+1)
            for i in range(5):
                x,y,_=events(a[i],b[i],p[i],n,n)
                expected=np.rint(p[i]+((n-steps[:,None])*a[i]+steps[:,None]*b[i])/n).astype(int)-p[i]
                check(np.array_equal(y[np.searchsorted(x,steps,"right")-1],np.sum(expected**2,1)),"all changes")
                vals.append(np.sum(expected**2,1))
            cost=w@np.array(vals)
            k,v,stats=search(a,b,p,w,n)
            check(k==int(cost.argmin()) or abs(cost[k]-cost.min())<1.e-14,"argmin")
            check(abs(v-cost.min())<1.e-14,"horizon")
            total+=len(steps)
            pruned+=n-stats["stop"]
    print("five-row ticks",total,"outside",pruned)


if __name__=="__main__":
    test()
