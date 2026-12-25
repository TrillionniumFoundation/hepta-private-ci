"""Check every fitted block, exposed-prefix pilot, gradient and latent perturbation."""
import os
from pathlib import Path
import runpy
import torch

from demand_cpu import subset
from demand_reduce import slim
from tree_policy import check_sources,read,require,digest,dump


def verify():
    torch.set_num_threads(1)
    src=read("stream-source.json")
    check_sources(src)
    program=Path(os.environ["GRID_ROOT"])/"stream_public.py"
    require(src["program"]==digest(program),"program")
    c=runpy.run_path(str(program))
    inputs,_=c["data"]("cpu",c["PUBLIC_NUMBERS"])
    n=160
    sl=slice(0,n)
    p=c["project"](slim(c,inputs,n),inputs,sl)
    dense=c["project"](c["attach"](c["Finer"](inputs,sl,"cpu")),inputs,sl)
    net=c["Stream"](dense,"cpu")
    old=c["Origin"](dense,"cpu")
    reference=net.assess(dense)[0]
    fixed=net.pick%4<2
    with torch.no_grad():
        require(torch.equal(old.assess(dense)[0][fixed],reference[fixed]),"exact initial static arm")
        initial=net.initial(dense)
        require(torch.equal(initial[fixed],initial[~fixed]),"paired initialization")
    reference.sum().backward()
    for k in ("opt","rec"):
        setattr(p.tariff,k,getattr(p.tariff,k)[:4])
    grad=loss=0.
    total=0
    for lo in range(0,24,4):
        unit=subset(p,lo,c["Stream"])
        y=unit.assess(p)[0]
        y.sum().backward()
        loss=max(loss,float(abs(y.detach()-reference[lo:lo+4].detach()).max()))
        for x,v in zip(unit.parameters(),net.parameters(),strict=True):
            grad=max(grad,float(abs(x.grad-v.grad[lo:lo+4]).max()))
            total+=x.numel()
        require(unit.gain.grad[:2].count_nonzero()==0 and
                (unit.gain.grad[2:].abs().sum((1,2))>0.).all(),"active gradients")
    require(grad<1.e-7 and loss<1.e-7 and total==24*net.num,"grouping")
    ix=slice(c["CUTOFF"],c["CUTOFF"]+n)
    held=c["project"](c["Finer"](inputs,ix,"cpu"),inputs,ix)
    pilot=held.ridge
    base=held.innovation
    levels=[]
    with torch.no_grad():
        orders,_,z=net.deliver(held,True,"on")
        qty=orders.index_select(1,held.tree.groups[-1])
        expected=net.path(held,qty,z)
        for j in (1,2,3,4):
            rows=list(inputs)
            rows[-1]=inputs[-1].clone()
            if j==4:
                rows[-1][ix,2,2]=1.-inputs[-1][ix,2,2]
            else:
                rows[-1][ix,j:]=1.-inputs[-1][ix,j:]
            c["project"](held,rows,ix)
            require(torch.equal(held.ridge[:,:j],pilot[:,:j]),"forbidden input")
            for src,dst in zip((orders,z),net.deliver(held,True,"on")[::2]):
                require(torch.equal(src,dst),"writer not controller")
            actual=net.path(held,qty,z)
            require(torch.equal(actual[:,:,:j],expected[:,:,:j]) and
                    torch.equal(actual[fixed],expected[fixed]),"no change before event")
            levels.append(int(torch.count_nonzero(actual!=expected)))
        held.innovation=base
        require(min(levels[:3])>0 and not levels[-1],"working wire")
    result=dict(cases=n,parameters=total,loss=loss,gradient=grad,changed=levels,
          ridge=float(p.residual),sources={k:digest(k) for k in
          ("stream-source.json","test_innovation.py","demand_cpu.py","demand_reduce.py")})
    print(result)
    dump(Path("stream-check.json"),result)


if __name__=="__main__":
    verify()
