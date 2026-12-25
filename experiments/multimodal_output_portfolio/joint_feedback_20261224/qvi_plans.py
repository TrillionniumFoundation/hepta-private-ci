"""Q24 rollouts for input-conditioned population, default initialization and exchange controls."""
import hashlib
import os
from pathlib import Path
import runpy
import numpy as np
import torch

from origin_plans import (prepare as previous,learn,require,subset,Signals,fingerprint,digest,dump,read,
                          check_sources,PRICES,paths,panel)
from qvi_portfolio import QVI_FITS


def prepare():
    root=Path(os.environ["GRID_ROOT"])
    src=read("qvi-source.json")
    meta=read("qvi-training.json")
    check_sources(src)
    train=previous()[1]
    require(hashlib.sha256(train.T.tobytes()).hexdigest()==src["array"]==meta["draw"],"identical training")
    program=root/"qvi_public.py"
    weights=root/"qvi-weights.pt"
    require(digest(program)==src["program"] and digest(weights)==meta["checkpoint"],"binding")
    code=runpy.run_path(str(program))
    return code,train,torch.load(weights,weights_only=True,map_location="cpu"),meta


def physics(net,p,Law):
    x=p.features[None].expand(net.size,-1,-1,-1)
    z,a=net.initialize(x)
    body=Law(net.body)
    start=body.initial(z[:,:,0],a)
    default=body.initial(z[:,:,0],torch.zeros_like(a))
    motion=(start[0]-default[0]).abs().mean((1,2))
    shift=(start[1]-default[1]).abs().sum(-1).mean((1,2))/2
    require(not motion[:2].count_nonzero() and not shift[:2].count_nonzero(),"control")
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


@torch.no_grad()
def outcomes(units,raw):
    code,train,state,meta=units
    p=panel(code,train,raw)
    s=Signals(p)
    require(p.cuts==meta["cuts"] and p.thresholds==meta["thresholds"] and
            p.scale.tolist()==meta["scale"],"training data")
    rows=[]
    diagnostics=[]
    for lo in range(0,24,4):
        net=subset(p,lo,code["Population"])
        net.load_state_dict({k:v[lo:lo+4] for k,v in state.items()})
        require(fingerprint(net)==meta["final"][lo:lo+4],"weights")
        diagnostics.extend(physics(net,p,code["Law"]))
        a=paths(net,p,s,"on",False)
        b=paths(net,p,s,"off",False)
        net.disable=True
        c=paths(net,p,s,"on",False)
        require(np.array_equal(a[0][:,:2],c[0][:,:2]) and np.array_equal(a[3][:2],c[3][:2])
            and np.array_equal(a[3].sum(2),b[3].sum(2)) and np.array_equal(a[3].sum(2),c[3].sum(2))
            and np.array_equal(a[2],b[2]) and np.array_equal(a[2],c[2]),"same bill")
        rows.append((a[0],b[0],c[0],a[1],a[2],np.any(a[3]!=c[3],axis=(2,3)).mean(1)))
    values=[np.concatenate(x,axis=dim) for x,dim in zip(zip(*rows),(1,1,1,1,0,0))]
    return s,*values,diagnostics


def run():
    files=("QVI_PORTFOLIO.md","qvi-source.json","qvi-fit-check.json","qvi-training.json","qvi-compute.json",
           "qvi_plans.py","origin_plans.py","origin-plans.json","late_plans.py","demand_plans.py",
           "optional_motion.py","tree_reserve.py")
    dest=Path("qvi-plans.json")
    require(not dest.exists(),"fresh")
    units=prepare()
    s,a,b,c,*_,changed,tests=outcomes(units,units[1])
    plans,off,cut=[learn(s,x)[0]for x in (a,b,c)]
    ref=units[-1]["train"]["hard"]["price"]
    gap=float(abs(np.asarray([plans[str(f)]["lottery"]for f in PRICES])-ref).max())
    require(gap<(5.e-5 if units[-1]["actual_cuda"] else 2.e-12),"train")
    require(s.codes==read("origin-plans.json")["codes"],"coverage")
    dump(dest,dict(fits=QVI_FITS,plans=plans,matched=off,erased=cut,codes=s.codes,
             physical=tests,changed=changed.tolist(),gap=gap,sources={k:digest(k)for k in files}))
    print(gap,"price error")


if __name__=="__main__":
    run()
