"""Frozen source, independent optimizer blocks and restartable CPU accumulation."""
import os
import time
from pathlib import Path
import runpy
import resource
import torch
import numpy as np

from demand_cpu import subset
from demand_reduce import slim
from tree_policy import check_sources,read,require,digest,dump


def checkpoint(path,state):
    tmp=path.with_suffix(".writing")
    with tmp.open("wb") as f:
        torch.save(state,f)
    tmp.replace(path)


def train(root):
    torch.set_num_threads(1)
    t=time.monotonic()
    src=read("qvi-source.json")
    check_sources(src)
    validation=read("qvi-fit-check.json")
    check_sources(validation)
    require(max(validation["loss"],validation["gradient"])<1.e-7,"gradient parity")
    program=root/"qvi_public.py"
    require(digest(program)==src["program"],"program")
    c=runpy.run_path(str(program))
    store=root/"qvi-blocks"
    store.mkdir(exist_ok=True,mode=0o700)
    dest=Path("qvi-training.json")
    weights=root/"qvi-weights.pt"
    require(not dest.exists(),"completed")
    source,_=c["data"]("cpu",c["PUBLIC_NUMBERS"])
    n=c["CUTOFF"]
    p=c["wire"](slim(c,source,n),source,slice(0,n))
    size=c["STAGES"]
    for k in ("opt","rec"):
        setattr(p.tariff,k,getattr(p.tariff,k)[:4])
    start=[]
    chunks=[]
    results=[]
    script=digest("qvi_cpu.py")
    for lo in range(0,24,4):
        net=subset(p,lo,c["Population"])
        initial=c["fingerprint"](net)
        start.extend(initial)
        solver=c["origin_solver"](net)
        record=[]
        ckpt=store/("%02d.pt"%lo)
        data=dict(script=script,program=src["program"],lo=lo,initial=initial)
        elapsed=0.
        j0=0
        if ckpt.exists():
            z=torch.load(ckpt,weights_only=True,map_location="cpu")
            require(z["binding"]==data,"version")
            net.load_state_dict(z["weights"])
            solver.load_state_dict(z["adam"])
            record=z["record"]
            elapsed=z["seconds"]
            j0=z["step"]
        wall=time.monotonic()
        for j in range(j0+1,size+1):
            u=c["step"](net,solver,p)
            if j in (1,8,32,96,size):
                g=net.adapter.grad
                require(g[:2].count_nonzero()==0 and g[2:].norm()>0 and u.isfinite().all(),"optimizer")
                record.append(dict(step=j,losses=u.tolist(),signal=float(g.norm())))
                print("fit",lo,j,round(time.monotonic()-t,2),flush=True)
            if j%16==0 or j==size:
                checkpoint(ckpt,dict(binding=data,weights=net.state_dict(),adam=solver.state_dict(),
                                    step=j,record=record,seconds=elapsed+time.monotonic()-wall))
        require(net.passes==size-j0,"coarse pass count")
        results.append(dict(prefix=c["check_population"](net,p),soft=c["measures"](net,p,False),
                            hard=c["measures"](net,p,True)))
        chunks.append(torch.load(ckpt,weights_only=True,map_location="cpu"))
    full=c["Population"](p,"cpu")
    require(start==c["fingerprint"](full) and len(set(start))==3,"initialization")
    state={k:torch.cat([x["weights"][k] for x in chunks]) for k in full.state_dict()}
    full.load_state_dict(state)
    for k in ("opt","rec"):
        setattr(p.tariff,k,getattr(p.tariff,k).repeat(6,1))
    history=[]
    for rows in zip(*(v["record"]for v in chunks),strict=True):
        require(len({a["step"]for a in rows})==1,"alignment")
        history.append(dict(step=rows[0]["step"],losses=sum([a["losses"]for a in rows],[]),
                            signal=sum(a["signal"]**2 for a in rows)**.5))
    info=dict(fits=c["QVI_FITS"],device="cpu",actual_cuda=False,torch=str(torch.__version__),
              draw=src["array"],passes=size,steps=size,params=full.num,trace=history,start=start,
              final=c["fingerprint"](full),cuts=p.cuts,thresholds=p.thresholds,fees=c["PRICES"],
              adapter=full.adapter.detach().norm(dim=1).tolist(),
              block_seconds=[z["seconds"]for z in chunks],scale=p.scale.tolist(),
              sources={k:digest(k) for k in ("qvi-source.json","qvi-fit-check.json","qvi_cpu.py")})
    def merge(tag):
        return {name:np.concatenate([z[tag][name]for z in results],axis=-1).tolist()
                for name in ("objective","price","pay","send")}
    info["train"]=dict(n=len(p.y),nodes=p.tree.width,coarse=p.old.width,
                       prefix=max(z["prefix"]for z in results),soft=merge("soft"),hard=merge("hard"))
    if weights.exists():
        old=torch.load(weights,weights_only=True,map_location="cpu")
        require(all(torch.equal(x,old[k]) for k,x in state.items()),"prior save")
    else:
        checkpoint(weights,state)
    info.update(checkpoint=digest(weights),peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                seconds=time.monotonic()-t,optimizer_seconds=sum(z["seconds"]for z in chunks))
    dump(dest,info)
    print("training",info["seconds"],info["peak"])


if __name__=="__main__":
    os.umask(0o077)
    train(Path(os.environ["GRID_ROOT"]))
