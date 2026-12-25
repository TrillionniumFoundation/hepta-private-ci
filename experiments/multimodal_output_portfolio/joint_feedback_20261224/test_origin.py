"""CPU dense/blocked training equivalence, intervention and direct path reconstruction."""
import os
from pathlib import Path
import runpy

from demand_reduce import slim
from demand_cpu import subset
from verify_spoken import read,sources,sha
from origin_encoder import torch,np,require,wire,origin_check


def test():
    manifest=read("origin-source.json")
    sources(manifest)
    path=Path(os.environ["GRID_ROOT"])/"origin_public.py"
    require(sha(path)==manifest["program"],"bind")
    code=runpy.run_path(str(path))
    torch.set_num_threads(1)
    source,_=code["data"]("cpu",code["PUBLIC_NUMBERS"])
    n=192
    sl=slice(0,n)
    a=wire(code["attach"](code["Finer"](source,sl,"cpu")),source,sl)
    b=wire(slim(code,source,n),source,sl)
    net=code["Origin"](a,"cpu")
    with torch.no_grad():
        require(origin_check(net,a)==0,"prefix")
        net.bypass=True
        # Original parent evaluator, with readouts and quantity taken from this architecture.
        ref=code["Program"].price(net,a,True)
        got=net.price(a,True)
        require(all(torch.equal(x,y) for x,y in zip(ref,got)),"parent")
        net.bypass=False
        q,z,p=net.deliver(a,True,"on")
        group=a.tree.groups[-1]
        qty=q[:,group]
        pred=net.path(a,qty,p)
        x=net.initial(a)[:,:,None,:]
        y=(x+(p[:,group]-a.start)).clamp(0.,1.)
        independent=x*(1.-qty[...,1:].cumsum(2))+(qty[...,1:]*y).cumsum(2)
        require(abs(independent-pred).max()<1.e-7,"convexity")
        saved=a.encoder
        a.encoder=saved.roll(1,0)
        q1,z1,p1=net.deliver(a,True,"on")
        require(all(torch.equal(r,t) for r,t in zip((q,z,p),(q1,z1,p1))) and
                not torch.equal(net.initial(a),x[:,:,0]),"noninterference")
        a.encoder=saved
    goal=net.assess(a)[0]
    goal.sum().backward()
    b.tariff.opt.zero_()
    for key in ("rec","opt"):
        val=getattr(b.tariff,key)
        require(torch.equal(val,val[:4].repeat(6,1)),"period")
        setattr(b.tariff,key,val[:4])
    mx=0.
    for lo in range(0,24,4):
        group=subset(b,lo,code["Origin"])
        v=group.assess(b)[0]
        v.sum().backward()
        require(torch.allclose(v,goal[lo:lo+4],atol=1.e-7,rtol=1.e-6),"objective")
        for f,g in zip(group.parameters(),net.parameters(),strict=True):
            buf=g.grad[lo:lo+4]
            require(torch.allclose(f.grad,buf,atol=1.e-7,rtol=1.e-5),"gradient")
            mx=max(mx,float((f.grad-buf).abs().max()))
    print("24 matches, affine residual and Q24 convexity, maximum gradient error",mx)


if __name__=="__main__":
    test()
