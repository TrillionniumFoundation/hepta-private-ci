"""Replay stored networks and freeze acquisition decisions only on training records."""
from pathlib import Path
import os
import runpy

from origin_plans import (torch,np,prepare as original,read,check_sources,digest,dump,require,PRICES,
                          learn,subset,Signals,fingerprint,Compressed,reconstruct,CUTOFF,first)
from innovations import STREAM_FITS


def prepare():
    root=Path(os.environ["GRID_ROOT"])
    _,train,_,_=original()
    src=read("stream-source.json")
    meta=read("stream-training.json")
    check_sources(src)
    check_sources(meta)
    path=root/"stream_public.py"
    ck=root/"stream-weights.pt"
    require(src["program"]==digest(path) and src["array"]==meta["draw"] and
            digest(ck)==meta["checkpoint"],"model")
    code=runpy.run_path(str(path))
    return code,train,torch.load(ck,weights_only=True,map_location="cpu"),meta


def panel(units,raw):
    c,train,_,_=units
    data=reconstruct(train,raw)
    sl=slice(CUTOFF,None)
    space=c["Finer"].__init__.__globals__
    old=space["Tree"]
    try:
        space["Tree"]=Compressed
        p=c["project"](c["Finer"](data,sl,"cpu"),data,sl)
    finally:
        space["Tree"]=old
    p.tariff=c["Tariff"](p,"cpu")
    return p,data[-1][sl]


def pair(net,p,s,action,erased):
    n=net.passes
    rows=[]
    try:
        net.stored=net.coarse(p,True,action)
        net.erase=erased
        for blind,history in ((True,s.g),(False,s.r)):
            net.blind=blind
            trades,z,physical=net.deliver(p,True,action)
            for t in range(4):
                ids=history[t][p.tree.first]
                twin=first(ids)[ids]
                for x in (trades,z,physical):
                    require(torch.equal(x[:,:,t],x[:,twin,t]),"measurable")
            y,e,c,q=net.price(p,True,action)
            path=net.path(p,q,physical)
            alt=(1.-q[...,1:].cumsum(2))*net.initial(p)[:,:,None]+(
                q[...,1:]*net.proposals(p,physical)).cumsum(2)
            require(abs(alt-path).max()<1.e-7 and path.min()>=-2.e-7 and path.max()<=1.+2.e-7,"capital")
            rows.append((y,e,c,q))
    finally:
        net.blind=net.erase=False
        net.stored=None
    require(net.passes==n+1,"single pass")
    a,b=rows
    require(torch.equal(a[2],b[2]) and torch.equal(a[3],b[3]) and
            torch.equal(a[0][:,:,:2],b[0][:,:,:2]),"observation order")
    y,e,c,q=[torch.stack(v).double().numpy()for v in zip(*rows)]
    require(abs(y-(1.-e.sum(-1)/8.-e.max(-1)/2.-c)).max()<2.e-11,"quality")
    return y,e.mean(3),c[0].mean(2),q[0]


@torch.no_grad()
def outcomes(units,raw):
    code,train,weights,meta=units
    p,x=panel(units,raw)
    require(p.thresholds==meta["thresholds"] and p.cuts==meta["cuts"] and
            p.scale.tolist()==meta["scale"],"training reference")
    s=Signals(p)
    blocks=[]
    for lo in range(0,24,4):
        net=subset(p,lo,code["Stream"])
        net.load_state_dict({k:v[lo:lo+4] for k,v in weights.items()})
        require(fingerprint(net)==meta["final"][lo:lo+4],"network")
        a=pair(net,p,s,"on",False)
        b=pair(net,p,s,"off",False)
        c=pair(net,p,s,"on",True)
        require(np.array_equal(a[0][:,:2],c[0][:,:2]) and np.array_equal(a[0][:,:,:,0],c[0][:,:,:,0])
            and np.array_equal(a[3],c[3]) and np.array_equal(a[3].sum(2),b[3].sum(2))
            and np.array_equal(a[2],b[2]) and np.array_equal(a[2],c[2]),"orders")
        blocks.append((a[0],b[0],c[0],a[1],a[2]))
    prior=-p.base.double().log()[:,:,None]
    pilot=p.ridge.clamp(0.,1.)
    levels=(x[:,:1].expand_as(x),pilot[:,:1].expand_as(pilot),pilot)
    values=[]
    loss=[]
    for h in levels:
        err=torch.cat((prior,(h.double()-p.y[:,None]).square()),2)/p.scale
        loss.append(err.numpy().mean(1))
        values.append((1.-err.sum(-1)/8.-err.amax(-1)/2.-net.fee.double()/256.).numpy())
    return (s,*[np.concatenate(q,axis=j)for q,j in zip(zip(*blocks),(1,1,1,1,0))],
            np.stack(values),np.stack(loss))


def fit():
    dest=Path("stream-plans.json")
    require(not dest.exists(),"new")
    units=prepare()
    s,a,b,c,*_=outcomes(units,units[1])
    reference=units[-1]["train"]["hard"]
    plans,diff=learn(s,a,reference)
    matched=learn(s,b)[0]
    cut=learn(s,c)[0]
    require(s.codes==read("origin-plans.json")["codes"],"training signals")
    names=("INNOVATION.md","innovation_plans.py","stream-training.json","stream-source.json","stream-compute.json",
           "origin-plans.json","origin_plans.py","late_plans.py","optional_motion.py","tree_reserve.py")
    dump(dest,dict(sources={k:digest(k)for k in names},codes=s.codes,plans=plans,matched=matched,erased=cut,
                   gap=diff,fits=STREAM_FITS))
    print(diff,"price gap")


if __name__=="__main__":
    fit()
