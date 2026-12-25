"""The two update multiplicities, the eight null directions, and the train-only launch contract."""
from pathlib import Path
import os
import runpy
import torch
from demand_cpu import subset
from demand_reduce import slim
from tree_policy import check_sources,read,require,digest,dump
from qvi_bias import Separate


def test():
    torch.set_num_threads(1)
    root=Path(os.environ["GRID_ROOT"])
    binding=read("bias-source.json")
    check_sources(binding)
    old=read("qvi-source.json")
    check_sources(old)
    program=root/"bias_public.py"
    require(digest(program)==binding["program"] and old["array"]==binding["array"],"immutable input")
    c=runpy.run_path(str(program))
    tensors,_=c["data"]("cpu",c["PUBLIC_NUMBERS"])
    n=32
    sl=slice(0,n)
    p=c["wire"](slim(c,tensors,n),tensors,sl)
    d=c["wire"](c["attach"](c["Finer"](tensors,sl,"cpu")),tensors,sl)
    net=c["Separate"](d,"cpu")
    original=c["Population"](d,"cpu")
    require(c["fingerprint"](net)==c["fingerprint"](Separate(d,"cpu"))==
        c["fingerprint"](original),"same-device pairing")
    prior=runpy.run_path(str(root/"qvi_public.py"))
    cpu=prior["Population"](d,"cpu")
    require(c["fingerprint"](net)==prior["fingerprint"](cpu) and all(
        torch.equal(x,y)for x,y in zip(net.parameters(),cpu.parameters(),strict=True)),"prior source on CPU")
    starts=c["fingerprint"](net)
    share=sum(x==y for x,y in zip(starts,read("qvi-training.json")["start"],strict=True))
    both=net.assess(d)[0]
    with torch.no_grad():
        require(torch.equal(original.assess(d)[0],both),"initial prices")
    both.sum().backward()
    raw=c["gradient_pair"](net)
    for k in ("opt","rec"):
        setattr(p.tariff,k,getattr(p.tariff,k)[:4])
    loss=grad=update=law=0.
    tested=0
    sums=[]
    for lo in range(0,24,4):
        part=subset(p,lo,c["Separate"])
        sol=c["origin_solver"](part)
        initial=part.body[:,68:76].detach().clone()
        y=part.assess(p)[0]
        y.sum().backward()
        loss=max(loss,float((y.detach()-both[lo:lo+4].detach()).abs().max()))
        for x,v in zip(part.parameters(),net.parameters(),strict=True):
            tested+=x.numel()
            grad=max(grad,float((x.grad-v.grad[lo:lo+4]).abs().max()))
        c["step"](part,sol,p)
        raw=max(raw,c["gradient_pair"](part))
        config=sol.param_groups[0]
        rate,decay,eps=[config[k]for k in ("lr","weight_decay","eps")]
        with torch.no_grad():
            g=part.body.grad[:,68:76]
            actual=part.body[:,68:76]+part.adapter.reshape(4,8,6)[:,:,5]
            factor=g.new_tensor([2.,2.,1.,1.])[:,None]
            predicted=(1.-decay*rate)*initial-factor*rate*g/(g.abs()+eps)
            update=max(update,float((predicted-actual).abs().max()))
            c["check_bias"](part,p)
            features=p.features[None].expand(part.size,-1,-1,-1)
            z,a=part.initialize(features)
            # The whole trajectory, including probabilities, not just the initial logits.
            u=part.body.detach().clone()
            scale=torch.arange(-4.,4.,dtype=u.dtype)/8.
            b=a.clone()
            u[:,68:76]+=scale
            b.reshape(4,8,6)[:,:,5]-=scale
            if lo%8:
                A,B=[],[]
                c["Law"](part.body).solve(z,a,keep=A)
                c["Law"](u).solve(z,b,keep=B)
                for (s,_),(r,_) in zip(A,B,strict=True):
                    for x,w in zip(s,r,strict=True):
                        law=max(law,float((x-w).abs().max()))
            sums.append(float(part.adapter.norm()))
    require(max(loss,grad)<1.e-7 and max(update,law,raw)<1.e-11 and tested==24*net.num,"errors")
    result=dict(cases=n,cpu_starts=starts,cpu_cuda_exact=share,loss=loss,gradient=grad,duplicate=raw,update=update,trajectory=law,parameters=tested,
                active=sums,sources={k:digest(k)for k in
                ("test_qvi_bias.py","bias-source.json","qvi-fit-check.json","demand_reduce.py","demand_cpu.py")})
    print(result)
    dump(Path("bias-check.json"),result)


if __name__=="__main__":
    test()
