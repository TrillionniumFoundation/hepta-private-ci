"""Compare the in-training recursion with the independent tree pricer, including tangents."""
from types import SimpleNamespace
import numpy as np
import torch

from tree_risk import Tree
from demand import PRICES,attach
from optional_motion import Price,BASE,U,V,require,first


def price_arrays(s,y):
    w=np.full(y.shape[2],1./y.shape[2])
    q=[]
    pay=[]
    route=[]
    for k in ("constant","recursive"):
        p=Price(s,y,w,k)
        vals=[]
        branches=[]
        masks=[]
        for j in PRICES:
            offer=p.choices(j/256.)
            old,use=p.clock("gate",offer[1])
            lottery=p.root_value("gate",.5*(old+use))
            best=p.fit("gate",offer)["optional"]
            vals.append(np.where(np.arange(len(lottery))%4>=2,best[2],lottery))
            branches.append(best[0])
            masks.append(best[1])
        q.append(vals)
        pay.append(branches)
        route.append(masks)
    x=(np.arange(len(lottery))%2).astype(bool)
    def pick(z):
        return np.where(x.reshape(1,-1,*([1]*(np.ndim(z[0])-2))),z[1],z[0])
    r=pick(q)
    return V(U(r,BASE).mean(0),BASE),r,pick(pay),pick(route)


def run():
    rng=np.random.default_rng(98343)
    torch.set_num_threads(1)
    n=89
    bits=rng.integers(0,2,(n,4)).astype(float)
    a=bits[:,:,None].copy()
    b=a.copy()
    b[:,2,0]+=2*rng.integers(0,4,n)
    g,r=[Tree(x,bits,"cpu",torch.float64)for x in (a,b)]
    s=SimpleNamespace(g=g.raw,r=r.raw,bit=bits)
    p=SimpleNamespace(old=g,tree=r,features=torch.zeros(1))
    market=attach(p).tariff
    y=rng.normal(.35,.9,(2,24,n,4))
    y[1,:,:,:2]=y[0,:,:,:2]
    direction=rng.normal(size=y.shape)
    direction[1,:,:,:2]=direction[0,:,:,:2]
    z=torch.tensor(y,requires_grad=True)
    result=market.evaluate(z[0],z[1])
    expected=price_arrays(s,y)
    for a,b in zip(result,expected,strict=True):
        require(np.allclose(a.detach().numpy(),b,atol=2.e-12,rtol=0.),"policy")
    result[0].sum().backward()
    delta=1.e-6
    d1=(z.grad.numpy()*direction).sum((0,2,3))
    d2=(price_arrays(s,y+delta*direction)[0]-price_arrays(s,y-delta*direction)[0])/(2.*delta)
    require(np.min(z.grad.numpy())>=0. and np.max(abs(d1-d2))<2.e-8,"envelope tangent")
    # Fixed risk collapses to an ordinary lottery over survival, fees, and the two delivery branches.
    paid=y[1,None]-np.array(PRICES)[:,None,None,None]/256.*np.array([0,0,1,1])
    flat=V(.5*U(paid,BASE).mean((0,2,3))+.5*U(y[0],BASE).mean((1,2)),BASE)
    require(max(abs(flat[::4]-expected[0][::4]))<2.e-12,"fixed price")
    print("maps",expected[2].size,expected[3].size,"tangent",max(abs(d1-d2)))


if __name__=="__main__":
    run()
