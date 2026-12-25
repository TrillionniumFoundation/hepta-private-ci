"""Read realized receipts only after execution. Reconstruct the losses and the resulting information law."""
import os
import sys
from pathlib import Path
import time
import numpy as np
import torch

from grid_stream import panels
from tree_exit_eval import weights
from sense_live import MODELS
from sense import MUTE,SEND
from demand_eval import apply,PRICES
from demand_plans import prepare,reconstruct,Compressed,CUTOFF,Signals,read,check_sources,require,digest,dump,subset
from optional_motion import U,V,BASE,first


def score(s,y,w,paid):
    # Group by the realized information. At gate time the value is priced before the reveal.
    coeff=.15+.6*s.bit
    v=y[:,-1]
    n=len(w)
    for t in (3,2,1,0):
        b=coeff[:,t]
        if t==3:
            g=np.where(paid,s.r[t]+s.g[t].max()+1,s.g[t])
        else:
            g=s.g[t]
        z=(U(y[:,t],b)+(3.-t)*U(v,b))/(4.-t)
        mass=np.bincount(g,weights=w)
        value=np.bincount(g,weights=w*z)
        v=V(value[g]/mass[g],b)
    return V(w@U(v,BASE),BASE)


def get(path):
    with np.load(path,allow_pickle=False)as saved:
        return dict(saved)


def expand(z,k):
    return tuple(z[h+str(k)][z["link"+str(k)]]for h in ("order","text","physical"))


def readout(net,p,rows):
    q,z,h=[torch.from_numpy(np.stack(a,1))for a in zip(*rows)]
    q=q.double()/2**24
    amount=q*net.prices
    require((amount>=0.).all() and (q.sum(1)<=1.).all() and amount.sum((1,2)).max()<=15.,"budget")
    fee=(amount.sum(2).cumsum(1)/16.+net.fee)/256.
    ix=p.tree.groups[-1]
    legal=p.command[ix]
    mass=(z[:,None,:,:4].masked_fill(legal[:,:,None,:]==0.,-torch.inf).softmax(-1)*
          p.labels[:,None,None,:4]).sum(3)
    for left,right in ((4,8),(8,33),(33,43)):
        prob=(z[:,:,left:right].softmax(2)*p.labels[:,None,left:right]).sum(2)
        mass=mass*prob[:,None]
    text=p.base+(63./64.)*((mass-p.base[:,:,None])*q[:,None,:,0]*net.tri).sum(2)
    physical=net.start+(q[:,:,1:]*(h-net.start)).cumsum(1)
    e=torch.cat((-text.log()[:,:,None],(physical-p.y[:,None]).square()),2)/net.scale
    y=1.-e.sum(2)/8.-e.amax(2)/2.-fee
    require(torch.isfinite(y).all(),"outcome")
    return y.numpy(),e.numpy(),fee.numpy()


def market(code,train,raw):
    scope=code["Finer"].__init__.__globals__
    old=scope["Tree"]
    scope["Tree"]=Compressed
    try:
        p=code["Finer"](reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    finally:
        scope["Tree"]=old
    return p


def value(home,key,code,train,states,group,plan):
    raw,ids=group
    n=len(raw)
    w,_=weights(ids)
    p=market(code,train,raw)
    s=Signals(p)
    controls,missed=apply(plan,s)
    totals=read("demand-"+key+".json")
    require(totals["missing"]==missed,"prefix index")
    folder=home/"full"/key
    gap=np.zeros(10)
    difference=np.zeros(3)
    paid=sent=units=early_orders=all_orders=0
    for i in MODELS:
        lo=4*(i//4)
        net=subset(p,lo,code["Buyer"])
        net.load_state_dict({k:v[lo:lo+4]for k,v in states[0].items()})
        # Use the original four-model tensor shapes for both unconditional reference passes.
        oracle=[]
        for blind in (True,False):
            net.blind=blind
            q,z,h=net.deliver(p,True,"on")
            oracle.append([v[i-lo,p.tree.groups[-1]].numpy()for v in (q*2**24,z,h)])
        name=f"{i}-start.npz"
        before=get(home/"early"/key/name)
        after=get(folder/name)
        require(set(before)==set(after) and all(np.array_equal(before[k],after[k])for k in before),"early expiry")
        start=[expand(before,t) for t in (0,1)]
        early_orders+=2*n*4
        for j,price in enumerate(PRICES):
            data=get(folder/f"{i}-{price}.npz")
            bought,used=data["bought"],data["used"]
            exercise,use=controls[j]["optional"]
            require(np.array_equal(exercise[i,s.g[2]],bought) and
                    np.array_equal(bought&use[i,s.r[2]],used),"execution")
            require(np.array_equal(np.where(used,SEND,MUTE)+256-price*bought,data["state"]),"balance")
            path=start+[expand(data,t)for t in (0,1)]
            for t,row in enumerate(path):
                for k,v in enumerate(row):
                    expect=np.where(used[:,None],oracle[1][k][:,t],oracle[0][k][:,t])
                    difference[k]=max(difference[k],np.max(abs(expect-v)))
            changed=(oracle[0][0]!=oracle[1][0]).any((1,2))&used
            y,e,cost=readout(net,p,path)
            bill=price/256.*bought
            y[:,2:]-=bill[:,None]
            ce=score(s,y,w,bought)
            v=np.r_[ce,w@bought,w@used,w@changed,.5*w@bill,w@cost.mean(1),w@e.mean(1)]
            gap=np.maximum(gap,abs(v-totals["values"]["optional"][j][i]))
            paid+=int(bought.sum())
            units+=price*int(bought.sum())
            sent+=int(used.sum())
            all_orders+=n*4*4
    print(key,paid,sent,difference,gap,flush=True)
    passed=bool(difference[0]==0. and max(difference)<1.e-6 and max(gap)<2.e-12)
    return dict(passed=passed,n=n,paid=paid,used=sent,units=units,early_orders=early_orders,orders=all_orders,
                absolute=difference.tolist(),gap=gap.tolist())


@torch.no_grad()
def run(root,home,single):
    start=time.monotonic()
    out=Path("sense-single.json" if single else "sense-results.json")
    require(not out.exists(),"new")
    early,full=[read(home/k/"result.json")for k in ("early","full")]
    for d in (early,full):
        check_sources(d)
        require(d["weights"]==read("demand-training.json")["checkpoint"],"checkpoint")
    names=("sense_prepare.py","sense_score.py","grid_stream.py","demand-plans.json","demand_eval.py",
           "demand_plans.py","demand_reduce.py","demand_cpu.py","optional_motion.py","tree_reserve.py",
           *["demand-"+k+".json"for k in full["panels"]])
    if not single:
        names+=("sense_batch.py","sense-single.json")
    hashes={k:digest(k)for k in names}
    plan=read("demand-plans.json")
    code,train,states=prepare()
    source=panels(root)
    results={}
    for key,item in full["panels"].items():
        row=value(home,key,code,train,states,source[key],plan)
        require(all(row[k]==item[k]for k in ("n","paid","used","units")),"tallies")
        results[key]=row
    require(all(digest(k)==v for k,v in hashes.items()),"frozen")
    if not single:
        require(all(p["passed"] for p in results.values()),"pricing")
    dump(out,dict(early=early,full=full,sources=hashes,panels=results,seconds=time.monotonic()-start))


if __name__=="__main__":
    require(sys.argv[1] in ("single","batch"),"mode")
    run(Path(os.environ["GRID_ROOT"]),Path(os.environ["SENSE_HOME"]),sys.argv[1]=="single")
