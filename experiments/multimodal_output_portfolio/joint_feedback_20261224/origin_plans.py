"""Freeze exercise maps only on TRAIN. Recheck causal delivery and isolate the input wire."""
from pathlib import Path
import os
import runpy
import numpy as np
import torch

from late_plans import (learn, require, subset, Signals, fingerprint, digest, dump, read, check_sources,
                        first, reconstruct, Compressed, CUTOFF, PRICES)
from origin_encoder import ORIGIN_FITS, wire


def prepare():
    root=Path(os.environ["GRID_ROOT"])
    src=read("origin-source.json")
    meta=read("origin-training.json")
    check_sources(src)
    path=root/"origin_public.py"
    checkpoint=root/"origin-weights.pt"
    require(digest(path)==src["program"] and digest(checkpoint)==meta["checkpoint"],"source binding")
    code=runpy.run_path(str(path))
    torch.set_num_threads(1)
    import base64,lzma,hashlib
    buf=lzma.decompress(base64.b64decode(code["PUBLIC_NUMBERS"],validate=True))
    require(hashlib.sha256(buf).hexdigest()==src["array"]==meta["draw"],"data")
    train=np.frombuffer(buf,np.uint8).reshape(22,-1).T[:CUTOFF].copy()
    states=torch.load(checkpoint,weights_only=True,map_location="cpu")
    return code,train,states,meta


def panel(code,train,raw):
    space=code["Finer"].__init__.__globals__
    old=space["Tree"]
    inputs=reconstruct(train,raw)
    sl=slice(CUTOFF,None)
    try:
        space["Tree"]=Compressed
        p=wire(code["Finer"](inputs,sl,"cpu"),inputs,sl)
    finally:
        space["Tree"]=old
    p.tariff=code["Tariff"](p,"cpu")
    return p


def paths(net,p,s,action,erased):
    net.bypass=erased
    variable=net.passes
    rows=[]
    last=net.initial(p)
    try:
        net.stored=net.coarse(p,True,action)
        for hidden,groups in ((True,s.g),(False,s.r)):
            net.blind=hidden
            orders,z,physical=net.deliver(p,True,action)
            for t in range(4):
                g=groups[t][p.tree.first]
                m=first(g)[g]
                for x in (orders,z,physical):
                    require(torch.equal(x[:,:,t],x[:,m,t]),"timing")
            y,e,c,buy=net.price(p,True,action)
            if erased:
                ref=net.__class__.__mro__[3].price(net,p,True,action)
                require(all(torch.equal(a,b) for a,b in zip((y,e,c,buy),ref)),"old delivery")
            q=net.path(p,buy,physical)
            starts=last[:,:,None]
            unspent=1.-buy[...,1:].cumsum(2)
            proposals=physical[:,p.tree.groups[-1]]
            if not erased:
                proposals=(starts+(proposals-p.start)).clamp(0.,1.)
            other=unspent*starts+(buy[...,1:]*proposals).cumsum(2)
            require(unspent.min()>=0 and abs(other-q).max()<1.e-7 and
                    q.min()>=-2.e-7 and q.max()<=1.+2.e-7,"levels")
            rows.append((y,e,c,buy))
        a,b=rows
        require(net.passes==variable+1 and torch.equal(a[0][:,:,:2],b[0][:,:,:2]) and
                torch.equal(a[2],b[2]) and torch.equal(a[3],b[3]),"pure resale")
    finally:
        net.stored=None
        net.bypass=net.blind=False
    y,e,c,buy=[torch.stack(z).double().numpy() for z in zip(*rows)]
    require(abs(y-(1.-e.sum(-1)/8.-e.max(-1)/2.-c)).max()<2.e-11,"quality")
    return y,e.mean(3),c[0].mean(2),buy[0]


@torch.no_grad()
def outcomes(units,raw):
    code,train,state,meta=units
    p=panel(code,train,raw)
    s=Signals(p)
    require(p.cuts==meta["cuts"] and p.thresholds==meta["thresholds"] and
            abs(np.array(meta["encoder_mean"])-p.origin_mean.numpy()).max()<1.e-7,"cuts")
    rows=[]
    for lo in range(0,24,4):
        net=subset(p,lo,code["Origin"])
        net.load_state_dict({k:v[lo:lo+4] for k,v in state.items()})
        require(fingerprint(net)==meta["final"][lo:lo+4],"weights")
        a=paths(net,p,s,"on",False)
        b=paths(net,p,s,"off",False)
        c=paths(net,p,s,"on",True)
        require(np.array_equal(a[3],c[3]) and np.array_equal(a[3].sum(2),b[3].sum(2)) and
                np.array_equal(a[2],b[2]) and np.array_equal(a[2],c[2]),"same bill")
        rows.append((a[0],b[0],c[0],a[1],a[2]))
    # Passive controls receive the same input. Zero trade, no acquisition. Original elapsed fees.
    passive=[]
    for start in (p.start.expand_as(p.encoder),p.encoder,
                  (p.start+p.ols*(p.encoder-p.origin_mean)).clamp(0.,1.)):
        error=torch.cat((-p.base.double().log()[...,None],
                  (start-p.y).double().square()[:,None].expand(-1,4,-1)),2)/p.scale
        passive.append((1.-error.sum(2)/8.-error.amax(2)/2.-net.fee.double()/256.).numpy())
    return (s,*[np.concatenate(x,axis=dim) for x,dim in zip(zip(*rows),(1,1,1,1,0))],np.stack(passive))


def run():
    files=["ORIGIN.md","origin-source.json","origin-training.json","origin-compute.json","origin_plans.py",
           "origin_encoder.py","late_plans.py","demand_plans.py","optional_motion.py","tree_reserve.py"]
    require(not Path("origin-plans.json").exists(),"fresh")
    units=prepare()
    s,a,b,c,*_=outcomes(units,units[1])
    plans=learn(s,a)[0]
    no_trade=learn(s,b)[0]
    erased=learn(s,c)[0]
    diff=abs(np.asarray([plans[str(f)]["lottery"] for f in PRICES])-np.asarray(units[-1]["train"]["hard"]["price"]))
    gap=float(diff.max())
    require(gap<(5.e-5 if units[-1]["actual_cuda"] else 2.e-12),"price parity")
    require(s.codes==read("late-plans.json")["codes"],"purchase domain")
    dump(Path("origin-plans.json"),dict(fits=ORIGIN_FITS,plans=plans,matched=no_trade,erased=erased,
                      codes=s.codes,gap=gap,sources={k:digest(k) for k in files}))
    print("settled gap",gap)


if __name__=="__main__":
    run()
