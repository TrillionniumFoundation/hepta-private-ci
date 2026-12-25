"""CPU execution of the frozen program in four-fit groups, preserving per-fit optimizer state."""
from pathlib import Path
import time
import os
import runpy
import json
import resource

from av_data import digest,dump
from demand import (np,torch,step,PRICES,DEMAND_FITS,attach,Buyer,Finer,require,STAGES,parity,
                    CUTOFF,DIGEST,fingerprint,measures,check_paths)
from tree_policy import read,check_sources


def subset(panel,lo,Buyer):
    net=Buyer(panel,"cpu")
    for k,q in list(net.named_parameters()):
        setattr(net,k,torch.nn.Parameter(q.detach()[lo:lo+4].clone()))
    for k in ("pick","hcsn","risk","feedback","kind"):
        setattr(net,k,getattr(net,k)[lo:lo+4])
    net.size=4
    return net


def run(root,smoke=False):
    start=time.monotonic()
    src=read("demand-source.json")
    check_sources(src)
    path=root/"demand_public.py"
    require(digest(path)==src["program"],"same program")
    code=runpy.run_path(str(path))
    torch.set_num_threads(1)
    inputs,_=code["data"]("cpu",code["PUBLIC_NUMBERS"])
    p=code["attach"](code["Finer"](inputs,slice(0,200 if smoke else CUTOFF),"cpu"))
    make=code["Buyer"]
    unit=make(p,"cpu")
    before=code["fingerprint"](unit)
    require(before==read("motion-training.json")["start"],"starts")
    if smoke:
        reference=unit.assess(p)[0]
        reference.sum().backward()
    for h in ("opt","rec"):
        x=getattr(p.tariff,h)
        require(torch.equal(x,x[:4].repeat(6,1)),"training masks")
        setattr(p.tariff,h,x[:4])
    blocks=[]
    out=Path("demand-training.json")
    if not smoke:
        require(not out.exists(),"training")
    for lo in range(0,24,4):
        net=subset(p,lo,make)
        require(code["fingerprint"](net)==before[lo:lo+4],"block")
        if smoke:
            value=net.assess(p)[0]
            value.sum().backward()
            require(torch.allclose(value,reference[lo:lo+4],rtol=1.e-6,atol=1.e-7),"loss equivalence")
            for a,b in zip(net.parameters(),unit.parameters()):
                require(torch.allclose(a.grad,b.grad[lo:lo+4],rtol=1.e-5,atol=1.e-7),"gradient equivalence")
            continue
        checkpoint=Path(os.environ["DEMAND_PARTS"])/("demand-"+str(lo)+".pt")
        if checkpoint.exists():
            block=torch.load(checkpoint,weights_only=True,map_location="cpu")
            require(block["source"]==src["program"] and block["start"]==before[lo:lo+4] and
                    block["lo"]==lo and block["cpu"]==digest("demand_cpu.py"),"checkpoint")
            blocks.append(block)
            continue
        solver=torch.optim.AdamW([{"params":[x for k,x in net.named_parameters() if k not in ("actor","plan")],
                                   "lr":.005},{"params":[net.plan,net.actor],"lr":.012}],foreach=False)
        history=[]
        for j in range(1,STAGES+1):
            x=code["step"](net,solver,p)
            if j in (1,8,32,96,STAGES):
                require(torch.isfinite(x).all(),"finite")
                history.append(dict(step=j,losses=x.tolist()))
                print(lo,j,round(time.monotonic()-start,2),resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)
        block=dict(lo=lo,source=src["program"],start=before[lo:lo+4],cpu=digest("demand_cpu.py"),
                   state=net.state_dict(),trace=history,hard=code["measures"](net,p,True),
                   soft=code["measures"](net,p,False),prefix=code["check_paths"](net,p))
        with checkpoint.open("xb")as f:
            torch.save(block,f)
        blocks.append(block)
    if smoke:
        print("matched 24 objectives and all parameter gradients")
        return
    full={k:torch.cat([b["state"][k]for b in blocks])for k in unit.state_dict()}
    path=root/"demand-weights.pt"
    with path.open("xb")as stream:
        torch.save(full,stream)
    unit.load_state_dict(full)
    final=code["fingerprint"](unit)
    require(len(set(final+before))==27,"distinct")
    result={}
    for label in ("hard","soft"):
        result[label]={k:np.concatenate([x[label][k]for x in blocks],axis=int(k!="objective")).tolist()
                       for k in blocks[0][label]}
    trace=[dict(step=v["step"],losses=sum((b["trace"][j]["losses"]for b in blocks),[]))
           for j,v in enumerate(blocks[0]["trace"])]
    files=("demand-source.json","demand_cpu.py","motion-training.json","demand-compute.json")
    dump(out,dict(device="cpu",torch=str(torch.__version__),actual_cuda=False,block=4,params=unit.num,
            sources={k:digest(k)for k in files},trace=trace,steps=STAGES,checkpoint=digest(path),
            draw=DIGEST,fits=DEMAND_FITS,start=before,final=final,fees=PRICES,thresholds=p.thresholds,cuts=p.cuts,
            train=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,prefix=max(x["prefix"]for x in blocks),**result),
            rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,seconds=time.monotonic()-start))


if __name__=="__main__":
    import sys
    run(Path(os.environ["GRID_ROOT"]),"--smoke" in sys.argv)
