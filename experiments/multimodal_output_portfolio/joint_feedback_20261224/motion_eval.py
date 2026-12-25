"""Reprice the trained common-target factorial at equal participant weights."""
import time
import os
from pathlib import Path

from motion_bits import Extra,Finer,BATCH_FITS,CUTOFF,torch,np,require,compatible,parity,fingerprint
from tree_exit_eval import samples,weights,individual,NAMES
from tree_reserve import reconstruct
from tree_exit import price
from tree_policy import BASE,utility,inverse,Law,dump,digest,read,check_sources


def comparisons(a):
    # a [fit, group, metric]. Positive means higher utility or smaller loss.
    sign=np.array([1.,1.,-1.,-1.,-1.,-1.,-1.])
    arms={k:np.reshape(v,(3,2,2,2,*v.shape[1:])) for k,v in a.items()}
    v=arms["on"]
    gap=v[:,:,1]-v[:,:,0]
    risk=v[:,:,:,1]-v[:,:,:,0]
    arch=v[:,1]-v[:,0]
    def avg(x):
        return x.reshape(-1,*x.shape[-2:]).mean(0)*sign
    change=dict(more=avg(gap),more_fixed=avg(gap[:,:,0]),more_recursive=avg(gap[:,:,1]),
                more_leak=avg(gap[:,0]),more_paired=avg(gap[:,1]),risk=avg(risk),
                risk_low=avg(risk[:,:,0]),risk_high=avg(risk[:,:,1]),
                risk_more=avg(gap[:,:,1]-gap[:,:,0]),paired_more=avg(gap[:,1]-gap[:,0]),
                paired=avg(arch),exchange=avg(v-arms["off"]),use=avg(v[:,:,1]-arms["blank"][:,:,1]),
                retrain=avg(arms["blank"][:,:,1]-v[:,:,0]))
    require(np.max(abs(change["more"]-change["use"]-change["retrain"]))<1.e-11,"attribution")
    return change


def price_all(y,e,c,w,law):
    stop=[np.zeros(n,bool)for n in law.tree.width[:3]]
    values=[]
    for k in range(len(y)):
        a=price(law,y[k],stop,w)
        b=float(inverse(w@utility(y[k],BASE).mean(1),BASE))
        values.append([a,b,*list(w@e[k].mean(1)),w@c[k].mean(1)])
    return np.asarray(values)


@torch.no_grad()
def evaluate(net,train,raw,ids,key,ref):
    panel=Finer(reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    require(panel.cuts==ref["cuts"] and panel.thresholds==ref["thresholds"],"unchanged cutoffs")
    group,by=weights(ids)
    law=Law(panel.tree)
    original=Law(panel.old)
    net.blind=False
    compatible(net,panel,net.deliver(panel,True,"on"))
    require(parity(net,panel)==0.,"nonanticipation")
    arms={}
    cash={}
    timing=None
    error={}
    for k in ("on","off","blank"):
        net.blind=k=="blank"
        y,e,c,q=[x.double().numpy() for x in net.price(panel,True,"off" if k=="off" else "on")]
        cash[k]=(q.sum(2),c)
        require(y.shape==(24,len(raw),4) and np.max(abs(y-(1.-e.sum(3)/8.-e.max(3)/2.-c)))<2.e-12,
                "reward")
        if k=="blank":
            require(np.array_equal(y[:,:,:2],full[:,:,:2]) and np.array_equal(y[::4],full[::4])
                    and np.array_equal(y[1::4],full[1::4]),"prior terms")
        if k=="on":
            full=y
            timing=price_all(y,e,c,group,original)
        v=np.stack([price_all(y,e,c,w,law)for w in (group,*by)],1)
        arms[k]=v
        if key in ("train","dev"):
            orig=ref[key]
            require(panel.tree.width==orig["nodes"] and panel.old.width==orig["coarse"],"prefixes")
            cpu=np.array(orig[k])[:,[3,1,5,6,7,8,4]]
            error[k]=abs(cpu-v[:,0]).max(0).tolist()
    net.blind=False
    require(all(np.array_equal(a,b)for a,b in zip(cash["on"],cash["off"])),"integer conservation")
    diff=comparisons(arms)
    labels=("recursive","constant","text","image","audio","video","fee")
    summary={name:individual({k:u[1:,j]for k,u in diff.items()}) for j,name in enumerate(labels)}
    require(np.max(abs(timing[:,1:]-arms["on"][:,0,1:]))<1.e-14,"common static price")
    return dict(n=len(raw),groups=len(by),nodes=panel.tree.width,coarse=panel.old.width,parity=True,
                coarse_price=timing[:,0].tolist(),difference={k:v[0].tolist()for k,v in diff.items()},
                models={k:v[:,0].tolist()for k,v in arms.items()},people=summary,device_gap=error)


@torch.no_grad()
def run(root):
    t=time.monotonic()
    out=Path("motion-evaluation.json")
    require(not out.exists(),"new")
    files=("motion-training.json","motion-source.json","motion_eval.py","motion_bits.py","tree_risk.py",
           "tree_policy.py","tree_exit.py","tree_exit_eval.py","tree_reserve.py","motion-compute.json","tree-cpu.json")
    hashes={k:digest(k)for k in files}
    r=read(files[0])
    sources=read(files[1])
    check_sources(sources)
    require(digest(root/"motion_public.py")==sources["program"] and digest(root/"motion-weights.pt")==r["checkpoint"],
            "assets")
    torch.set_num_threads(1)
    d=samples(root)
    train=d["train"][0]
    panel=Finer(reconstruct(train,train),slice(CUTOFF,None),"cpu")
    net=Extra(panel,"cpu")
    require(fingerprint(net)==r["start"]==read("tree-cpu.json")["start"] and
            [list(x)for x in BATCH_FITS]==r["fits"],"identical initialization")
    net.load_state_dict(torch.load(root/"motion-weights.pt",map_location="cpu",weights_only=True))
    require(fingerprint(net)==r["final"],"trained weights")
    net.eval()
    panels={}
    for key in NAMES:
        row=evaluate(net,train,*d[key],key,r)
        panels[key]=row
        print(key,row["difference"]["more"],time.monotonic()-t,flush=True)
    require(fingerprint(net)==r["final"] and all(digest(k)==v for k,v in hashes.items()),"fixed")
    dump(out,dict(sources=hashes,panels=panels,seconds=time.monotonic()-t))


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
