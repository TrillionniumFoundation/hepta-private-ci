"""Full finite differences of three physical writers under an unaltered exchange path."""
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace
import os
import numpy as np
from innovation_plans import prepare,panel,subset,fingerprint,torch,Signals,require,read,digest,check_sources,dump
from innovation_eval import MOVING
from late_eval import Price,root,optional,apply,panels,weights,NAMES,person


@torch.no_grad()
def produce(units,raw):
    c,train,state,meta=units
    p,_=panel(units,raw)
    s=Signals(p)
    plans=read("stream-plans.json")
    check_sources(plans)
    book,missing=apply(plans,s,"plans")
    blocks=[]
    for lo in range(0,24,4):
        net=subset(p,lo,c["Stream"])
        net.load_state_dict({k:v[lo:lo+4]for k,v in state.items()})
        require(fingerprint(net)==meta["final"][lo:lo+4],"unchanged fit")
        net.stored=net.coarse(p,True,"on")
        x=p.innovation
        both=[]
        for blind in (True,False):
            net.blind=blind
            y,e,cost,q=net.price(p,True,"on")
            values=[]
            for m in range(8):
                keep=[int(bool(m>>j&1))for j in range(3)]
                p.innovation=x*x.new_tensor(keep)
                a,b,d,r=net.price(p,True,"on")
                require(torch.equal(cost,d) and torch.equal(q,r) and torch.equal(a[:,:,0],y[:,:,0]),"balance")
                same=[0]+[i+1 for i,v in enumerate(keep)if v]
                require(torch.equal(b[...,same],e[...,same]) and torch.equal(a[:2],y[:2]),"no cross-head rewrite")
                if m==0:
                    net.erase=True
                    require(torch.equal(net.price(p,True,"on")[0],a),"exact disconnection")
                    net.erase=False
                values.append(a[2:].double().numpy())
            p.innovation=x
            both.append(np.stack(values))
        blocks.append(np.stack(both))
    return s,np.concatenate(blocks,axis=2),book,missing


def price(batch,idx,w):
    s,y,book,_=batch
    def reduce(a):
        r=[np.unique(v[idx],return_inverse=True) for v in a]
        return [x[1]for x in r],r[2][0]
    g,i=reduce(s.g)
    r,j=reduce(s.r)
    sub=SimpleNamespace(bit=s.bit[idx],g=g,r=r)
    rules=[]
    for p in book:
        a,b=p["optional"]
        rules.append(dict(optional=(a[MOVING][:,i],b[MOVING][:,j])))
    return np.stack([root(optional(Price(sub,v[:,:,idx],w,"recursive"),rules))
                     for v in y.swapaxes(0,1)],axis=-1)


def effect(v):
    edges=np.zeros(v.shape[:-1]+(3,))
    for order in permutations(range(3)):
        m=0
        for j in order:
            n=m|(1<<j)
            edges[...,j]+=(v[...,n]-v[...,m])/6.
            m=n
    terms=v.copy()
    for j in range(3):
        for i in range(8):
            if i>>j&1:
                terms[...,i]-=terms[...,i^(1<<j)]
    require(np.max(abs(edges.sum(-1)+v[...,0]-v[...,7]))<5.e-12,"telescoping")
    for i in range(8):
        require(np.max(abs(sum(terms[...,j]for j in range(8)if (i&j)==j)-v[...,i]))<5.e-12,"reconstruct")
    return edges,terms


def collect(name,n,batch,v,by):
    old=read("stream-"+name+".json")
    check_sources(old)
    gap=max(float(abs(v[:,ix]-np.array(old["prices"][k])[MOVING]).max())for ix,k in ((0,"cut"),(7,"optional")))
    require(gap<2.e-10 and n==old["n"] and old["missing"]==batch[-1] and old["groups"]==len(by),"anchors")
    control=np.array(old["prices"]["optional"])[MOVING^2]
    edge,terms=effect(v)
    grouped=by.mean(1)
    per=effect(grouped)[0]
    changes=v.mean(0)-v[:,0].mean()
    signs=[person(grouped[:,j]-grouped[:,0])for j in range(8)]
    return dict(values=v.tolist(),edge=edge.tolist(),terms=terms.tolist(),n=n,gap=gap,groups=len(by),
        mean=changes.tolist(),control=(v.mean(0)-control.mean()).tolist(),signs=signs,
        marginal=[person(col)for col in per.T],primary=person(grouped[:,5]-grouped[:,7]))


def run():
    units=prepare()
    files=("HEADS.md","head_interventions.py","innovation_plans.py","innovation_eval.py","stream-plans.json",
           "late_eval.py","origin_population.py","stream-training.json")
    rec={}
    source=panels(Path(os.environ["GRID_ROOT"]))
    for k in (*NAMES,"first_lists"):
        if k=="first_lists":
            from origin_population import first_panel
            raw,parts=first_panel()
            batch=produce(units,raw)
            by=np.stack([np.mean([price(batch,j,np.full(len(j),1./len(j))) for speaker in group
                                  for j in speaker],axis=0)for group in parts])
            central=by.mean(0)
        else:
            raw,ids=source[k]
            batch=produce(units,raw)
            w,each=weights(ids)
            central=price(batch,np.arange(len(raw)),w)
            by=np.stack([price(batch,np.flatnonzero(h),h[h>0])for h in each])
        rec[k]=collect(k,len(raw),batch,central,by)
        print(k,np.round(rec[k]["mean"],6),np.round(np.mean(rec[k]["edge"],0),6),flush=True)
        del batch
    matrix=np.array([v["mean"]for v in rec.values()])
    out=Path("head-interventions.json")
    require(not out.exists(),"fresh")
    dump(out,dict(sources={k:digest(k)for k in (*files,*("stream-"+z+".json"for z in rec))},
         exploratory=True,panels=rec,worst=matrix.min(0).tolist(),regret=(matrix.max(1,keepdims=True)-matrix).max(0).tolist()))


if __name__=="__main__":
    run()
