"""Freeze training-only controls, including the original T4 counterfactuals, before pricing transfer."""
from pathlib import Path
import time
import os
import runpy

from demand import (np,torch,CUTOFF,DEMAND_FITS,PRICES,require,fingerprint)
from demand_cpu import subset
from demand_reduce import Compressed
from motion_bits import BATCH_FITS
from optional_motion import (market,Signals,Price,HIGH,U,V,BASE,first,read,digest,dump,check_sources,encode)
from tree_reserve import reconstruct

ACTS=("decline","send","static","buy","optional")
FITS=DEMAND_FITS+[(BATCH_FITS[i][0],BATCH_FITS[i][1],"always",BATCH_FITS[i][3])for i in HIGH]
RECUR=np.asarray([x[-1]=="recursive"for x in FITS])


def prepare():
    root=Path(os.environ["GRID_ROOT"])
    info=read("demand-training.json")
    check_sources(info)
    src=read("demand-source.json")
    check_sources(src)
    old,train=market()
    program=root/"demand_public.py"
    state=root/"demand-weights.pt"
    require(src["program"]==digest(program) and digest(state)==info["checkpoint"],"training receipt")
    code=runpy.run_path(str(program))
    weights=torch.load(state,map_location="cpu",weights_only=True)
    return code,train,(weights,old.state_dict())


@torch.no_grad()
def outcomes(code,train,states,raw):
    space=code["Finer"].__init__.__globals__
    old=space["Tree"]
    space["Tree"]=Compressed
    try:
        panel=code["Finer"](reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    finally:
        space["Tree"]=old
    s=Signals(panel)
    checks=read("demand-training.json")
    require(checks["cuts"]==panel.cuts and checks["thresholds"]==panel.thresholds,"fixed codes")
    reference=read("motion-training.json")
    arrays=[]
    firstpos=panel.tree.first
    for r,weights in enumerate(states):
        for lo in range(0,24,4):
            net=subset(panel,lo,code["Buyer"])
            net.load_state_dict({k:v[lo:lo+4]for k,v in weights.items()})
            require(fingerprint(net)==(reference if r else checks)["final"][lo:lo+4],"weights")
            positions=slice(2,None)if r else slice(None)
            net.blind=True
            hidden=net.deliver(panel,True,"on")
            net.blind=False
            seen=net.deliver(panel,True,"on")
            for a,b in zip(hidden,seen,strict=True):
                require(torch.equal(a[:,:,:2],b[:,:,:2]),"prior")
                for path,z in ((s.g,a),(s.r,b)):
                    for t in range(4):
                        idx=path[t][firstpos]
                        require(torch.equal(z[:,:,t],z[:,first(idx)[idx],t]),"measurability")
            a,b=net.both(panel,True)
            require(torch.equal(a[3].sum(2),b[3].sum(2)) and torch.equal(a[2],b[2]) and
                    torch.equal(a[0][:,:,:2],b[0][:,:,:2]),"budget")
            y,e,c=[torch.stack([u[positions],v[positions]]).double().numpy()for u,v in zip(a[:3],b[:3])]
            require(abs(y-(1.-e.sum(4)/8.-e.max(4)/2.-c)).max()<2.e-12,"quality")
            arrays.append((y,e.mean(3),c[0].mean(2),(a[3][positions]!=b[3][positions]).any((2,3)).numpy()))
    y,e,c,d=[np.concatenate(x,axis=k)for x,k in zip(zip(*arrays),(1,1,0,0))]
    require(y.shape==(2,len(FITS),len(raw),4) and e.shape==y.shape,"fits")
    return s,y,e,c,d


def both_prices(s,y):
    w=np.full(len(s.g[0]),1./len(s.g[0]))
    return [Price(s,y,w,risk)for risk in ("constant","recursive")]


def own(a,b):
    return np.where(RECUR.reshape((-1,)+(1,)*(np.ndim(a)-1)),b,a)


def learn(s,y,raw):
    q=both_prices(s,y)
    old=read("optional-plans.json")
    require(s.codes==old["codes"],"prior controls")
    gap=0.
    choices={}
    for j,price in enumerate(PRICES):
        terms=[p.choices(price/256.)for p in q]
        menus=[p.fit("gate",a) for p,a in zip(q,terms)]
        item={}
        for k in ACTS:
            buy,use,v=[own(*a)for a in zip(*[x[k]for x in menus])]
            item[k]=dict(ce=v.tolist())
            if k in ("buy","optional","static"):
                item[k]["pay"]=encode(buy)
            if k=="optional":
                item[k]["send"]=encode(use)
            for i in range(12):
                key=("constant","recursive")[i%2]+"-gate"
                ref=old["tables"][key]["rows"][str(price)]["ce"][k][i]
                gap=max(gap,abs(ref-v[24+i]))
        lottery=own(*[p.root_value("gate",.5*(p.close+p.pool(a[1])))for p,a in zip(q,terms)])
        current=np.where(np.arange(24)%4<2,lottery[:24],np.array(item["optional"]["ce"][:24]))
        gap=max(gap,float(max(abs(current-raw["price"][j]))))
        item["lottery"]=lottery.tolist()
        choices[str(price)]=item
    require(gap<2.e-12,"integer training and original controls")
    return choices,gap


def run():
    dest=Path("demand-plans.json")
    require(not dest.exists(),"new")
    files=("DEMAND.md","demand-training.json","demand-source.json","demand_plans.py",
           "demand_cpu.py","demand_reduce.py","demand.py","optional_motion.py","optional-plans.json",
           "tree_reserve.py","motion-source.json","motion-training.json")
    hashes={k:digest(k)for k in files}
    code,train,states=prepare()
    s,y,*_=outcomes(code,train,states,train)
    plans,gap=learn(s,y,read(files[1])["train"]["hard"])
    require(all(digest(k)==v for k,v in hashes.items()),"frozen")
    dump(dest,dict(sources=hashes,fits=FITS,codes=s.codes,plans=plans,error=gap))
    print("replay",gap)


if __name__=="__main__":
    run()
