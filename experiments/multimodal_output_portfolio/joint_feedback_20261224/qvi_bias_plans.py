"""Q24 rollouts for input-conditioned population, default initialization and exchange controls."""
import hashlib
import os
from pathlib import Path
import runpy
import numpy as np
import torch

from origin_plans import (prepare as previous,learn,require,subset,Signals,fingerprint,digest,dump,read,
                          check_sources,PRICES,paths,panel)
from qvi_bias import BIAS_FITS


def prepare():
    root=Path(os.environ["GRID_ROOT"])
    src=read("bias-source.json")
    meta=read("bias-training.json")
    check_sources(src)
    train=previous()[1]
    orig=read("qvi-training.json")
    require(meta["actual_cuda"] and orig["actual_cuda"] and orig["device"]==meta["device"] and
            meta["start"]==orig["start"] and all(a[0]==b[0]for a,b in zip(meta["trace"][0]["losses"],
            orig["trace"][0]["losses"],strict=True)),"frozen T4 pairing")
    require(hashlib.sha256(train.T.tobytes()).hexdigest()==src["array"]==meta["draw"],"identical training")
    program=root/"bias_public.py"
    weights=root/"bias-weights.pt"
    require(digest(program)==src["program"] and digest(weights)==meta["checkpoint"],"binding")
    code=runpy.run_path(str(program))
    return code,train,torch.load(weights,weights_only=True,map_location="cpu"),meta


def physics(net,p,Law):
    x=p.features[None].expand(net.size,-1,-1,-1)
    z,a=net.initialize(x)
    body=Law(net.body)
    start=body.initial(z[:,:,0],a)
    base=a.reshape(net.size,8,6).clone()
    base[:,:,:5].zero_()
    default=body.initial(z[:,:,0],base.flatten(1))
    motion=(start[0]-default[0]).abs().mean((1,2))
    shift=(start[1]-default[1]).abs().sum(-1).mean((1,2))/2
    controls=net.pick%4<2
    require(not motion[controls].count_nonzero() and not shift[controls].count_nonzero(),"control")
    if not len(net.indices()[1]):
        return torch.stack((motion,shift),1).tolist()
    total=torch.zeros_like(start[0])
    reset=total.clone()
    worst=total.clone()
    state=start
    for u in z.unbind(2):
        for _ in range(4):
            reset+=state[2][...,0]
            state,aux=body.tick(state,u)
            total+=aux[-1]
            b,l,h,e=state
            worst=torch.maximum(worst,(l.sum(-1)+h.sum(-1)+e-1.).abs())
            require(b.min()>=-.45 and b.max()<=-.05 and l.min()>=-1.e-13 and
                    h.min()>=-1.e-13 and e.min()>=-1.e-13,"distribution")
    require(worst.max()<1.e-12 and total.sum()>0,"active")
    require((total-h.sum(-1)-reset).abs().max()<1.e-12,"queue balance")
    return torch.stack((motion,shift,total.mean((1,2)),reset.mean((1,2)),worst.amax((1,2))),1).tolist()


def one(p,model,lo,state,meta):
    net=subset(p,lo,model)
    for k,q in list(net.named_parameters()):
        setattr(net,k,torch.nn.Parameter(q.detach()[:1].clone()))
    for k in ("pick","hcsn","risk","feedback","kind"):
        setattr(net,k,getattr(net,k)[:1])
    net.size=1
    net.load_state_dict({k:v[lo:lo+1]for k,v in state.items()})
    require(fingerprint(net)==meta["final"][lo:lo+1],"weight")
    return net


@torch.no_grad()
def outcomes(units,raw,cache=None):
    code,train,state,meta=units
    p=panel(code,train,raw)
    s=Signals(p)
    require(p.cuts==meta["cuts"] and p.thresholds==meta["thresholds"] and
            p.scale.tolist()==meta["scale"],"training data")
    import gc
    import sys
    import ctypes
    trim=ctypes.CDLL(None).malloc_trim if sys.platform.startswith("linux")else lambda x:None
    binding=hashlib.sha256(raw.tobytes()+str((raw.shape,meta["checkpoint"],meta["draw"],
          digest(__file__),digest("origin_plans.py"),digest("bias-source.json"))).encode()).hexdigest()
    n=len(raw)
    values=[np.empty((2,24,n,4))for _ in range(4)]+[np.empty((24,n)),np.empty(24)]
    def put(lo,block):
        for v,x in zip(values,block,strict=True):
            dest=v[:,lo:lo+1] if v.ndim==4 else v[lo:lo+1]
            require(x.shape==dest.shape and np.isfinite(x).all(),"shape")
            dest[:]=x
    diagnostics=[]
    for lo in range(24):
        if cache:
            file=Path(cache)/(binding+"-"+str(lo)+".npz")
            note=file.with_suffix(".sha")
            if file.is_file() and note.is_file():
                require(digest(file)==note.read_text(),"cached block")
                with np.load(file,allow_pickle=False)as z:
                    require(z["key"].item()==binding and z["lo"].item()==lo,"block metadata")
                    diagnostics.extend(z["tests"].tolist())
                    put(lo,(z["v"+str(j)]for j in range(6)))
                continue
        net=one(p,code["Separate"],lo,state,meta)
        require(code["check_bias"](net,p)==0.,"price-preserving fold")
        diagnostics.extend(physics(net,p,code["Law"]))
        a=paths(net,p,s,"on",False)
        b=paths(net,p,s,"off",False)
        net.disable=True
        c=paths(net,p,s,"on",False)
        require((lo%4>=2 or (np.array_equal(a[0],c[0]) and np.array_equal(a[3],c[3])))
            and np.array_equal(a[3].sum(2),b[3].sum(2)) and np.array_equal(a[3].sum(2),c[3].sum(2))
            and np.array_equal(a[2],b[2]) and np.array_equal(a[2],c[2]),"same bill")
        block=(a[0],b[0],c[0],a[1],a[2],np.any(a[3]!=c[3],axis=(2,3)).mean(1))
        put(lo,block)
        if cache:
            with file.with_suffix(".part").open("wb")as h:
                np.savez(h,key=binding,lo=lo,tests=diagnostics[-1:],**{"v"+str(j):x for j,x in enumerate(block)})
            file.with_suffix(".part").replace(file)
            note.write_text(digest(file))
        del a,b,c,block,net
        gc.collect()
        trim(0)
        print("checked",lo,flush=True)
    require(len(diagnostics)==24,"physical records")
    return s,*values,diagnostics


def run():
    files=("QVI_BIAS.md","bias-source.json","bias-check.json","bias-training.json","bias-compute.json",
           "qvi_bias_plans.py","qvi-plans.json","origin_plans.py","origin-plans.json","late_plans.py","demand_plans.py",
           "optional_motion.py","tree_reserve.py")
    dest=Path("bias-plans.json")
    require(not dest.exists(),"fresh")
    units=prepare()
    s,a,b,c,_,cost,changed,tests=outcomes(units,units[1],os.environ.get("BIAS_CACHE"))
    del _,cost
    plans,off,cut=[learn(s,x)[0]for x in (a,b,c)]
    ref=units[-1]["train"]["hard"]["price"]
    gap=float(abs(np.asarray([plans[str(f)]["lottery"]for f in PRICES])-ref).max())
    require(gap<(5.e-5 if units[-1]["actual_cuda"] else 2.e-12),"train")
    require(s.codes==read("origin-plans.json")["codes"],"coverage")
    dump(dest,dict(fits=BIAS_FITS,plans=plans,matched=off,erased=cut,codes=s.codes,
             physical=tests,changed=changed.tolist(),gap=gap,sources={k:digest(k)for k in files}))
    print(gap,"price error")


if __name__=="__main__":
    run()
