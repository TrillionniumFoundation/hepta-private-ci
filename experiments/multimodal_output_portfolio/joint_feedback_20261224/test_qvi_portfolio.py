"""Same training batch, four-fit block and dense public-operator comparison."""
import os
from pathlib import Path
import runpy
import time
import torch
from demand_cpu import subset
from demand_reduce import slim
from tree_policy import check_sources,read,require,digest,dump
from qvi_portfolio import Population
from origin_plans import prepare


def test():
    torch.set_num_threads(1)
    root=Path(os.environ["GRID_ROOT"])
    binding=read("qvi-source.json")
    check_sources(binding)
    path=root/"qvi_public.py"
    require(digest(path)==binding["program"],"fit file")
    c=runpy.run_path(str(path))
    inputs,_=c["data"]("cpu",c["PUBLIC_NUMBERS"])
    old=prepare()[0]
    prev,_=old["data"]("cpu",old["PUBLIC_NUMBERS"])
    for x,y in zip(inputs,prev,strict=True):
        require(len(x)==7680 and torch.equal(x,y[:7680]),"training rows only")
    n=64
    sl=slice(0,n)
    dense=c["wire"](c["attach"](c["Finer"](inputs,sl,"cpu")),inputs,sl)
    thin=c["wire"](slim(c,inputs,n),inputs,sl)
    net=c["Population"](dense,"cpu")
    direct=Population(dense,"cpu")
    check=c["fingerprint"]
    require(check(net)==check(direct) and len(set(check(net)))==3,"model source")
    ref=net.assess(dense)[0]
    with torch.no_grad():
        require(torch.equal(direct.assess(dense)[0],ref) and
                torch.equal(ref[net.pick%4<2],ref[net.pick%4>=2]),"initial pairing")
        require(c["check_population"](net,dense)==0.,"prefix")
    ref.sum().backward()
    for k in ("opt","rec"):
        setattr(thin.tariff,k,getattr(thin.tariff,k)[:4])
    loss=grad=0.
    total=0
    times=[]
    for lo in range(0,24,4):
        t=time.monotonic()
        unit=subset(thin,lo,c["Population"])
        y=unit.assess(thin)[0]
        y.sum().backward()
        times.append(time.monotonic()-t)
        loss=max(loss,float(abs(y.detach()-ref[lo:lo+4].detach()).max()))
        for x,v in zip(unit.parameters(),net.parameters(),strict=True):
            grad=max(grad,float(abs(x.grad-v.grad[lo:lo+4]).max()))
            total+=x.numel()
        a=unit.adapter.grad
        require(not a[:2].count_nonzero() and a[2:].norm(dim=1).min()>0 and
                unit.body.grad.norm(dim=1).min()>0 and unit.drive.grad.norm()>0,"gradient")
    require(grad<1.e-7 and loss<1.e-7 and total==24*net.num,"grouping")
    out=dict(cases=n,gradient=grad,loss=loss,parameters=total,seconds=times,
        sources={k:digest(k)for k in ("qvi-source.json","test_qvi_portfolio.py","origin_plans.py",
                                     "demand_cpu.py","demand_reduce.py")})
    print(out)
    dump(Path("qvi-fit-check.json"),out)


if __name__=="__main__":
    test()
