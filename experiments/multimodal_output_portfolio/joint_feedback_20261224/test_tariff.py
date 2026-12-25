"""Compare finite search and switch constraints with direct enumeration."""
from itertools import product
import numpy as np

from tariff import require,search,threshold,assign,route


def run():
    rng=np.random.default_rng(213)
    checked=pruned=0
    for j in range(48):
        d=rng.normal(size=(6,4,7))
        if j%2:
            d[:,2]=d[:,3]
        if not j%3:
            d[:,0]=0.
        x=np.array(list(product(range(4),repeat=6)),int)
        rows=d[np.arange(6)[None],x]
        exact=np.min(rows.sum(1),1).max()
        ans=search(d,list(range(4)))
        require(abs(exact-ans["minimum"])<1.e-12 and ans["upper"]>=exact-1.e-12,
                "exact minimum over scenarios")
        require(ans["pruned"]+ans["evaluated"]+ans["dominated"]==4**6,"coverage")
        checked+=len(x)
        pruned+=ans["pruned"]
        one=threshold(d[:,:,0],list(range(4)))
        ok=(x[:,1:]!=x[:,:-1]).sum(1)<=1
        require(abs(one["value"]-rows[ok,:,0].mean(1).max())<1.e-12,"single switch")
    print("exhaustive",checked,"bound pruned",pruned)


if __name__=="__main__":
    run()
