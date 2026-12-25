"""Fee units matter under nested nonlinear utility. Recompute entire weighted trees."""
import numpy as np
from types import SimpleNamespace
from innovation_fee import Fee,Price,PRICES,optional,root,require


def verify():
    rng=np.random.default_rng(77815)
    a=np.arange(128)
    bits=np.stack([(a>>k)&1 for k in (5,4,3,2)],axis=1)
    coarse=[a>>j for j in (5,4,3,2)]
    extra=[coarse[0],coarse[1],(a>>3)*2+(a&1),(a>>2)*2+(a&1)]
    s=SimpleNamespace(g=coarse,r=extra,bit=bits)
    q=rng.normal(0.,3.,(2,12,len(a),4))
    q[1,:,:,:2]=q[0,:,:,:2]
    w=rng.uniform(.03,1.,len(a))
    w/=sum(w)
    policies=[dict(optional=(rng.uniform(size=(12,16))>.3,rng.uniform(size=(12,32))>.5))
              for _ in PRICES]
    market=Price(s,q,w,"recursive")
    fee=Fee(market,policies)
    x=rng.uniform(-1.5,1.5,len(q[0]))
    other=q.copy()
    other[:,:,:,0]-=x[:,None]
    target=root(optional(Price(s,other,w,"recursive"),policies))
    recovered,gap=fee.solve(target)
    require(abs(x-recovered).max()<2.e-11 and gap<1.e-11 and abs(fee.current-target-x/4.).max()>.002,
            "nonlinear fee")
    print(fee.compare(policies,s,w),abs(x-recovered).max(),gap)


if __name__=="__main__":
    verify()
