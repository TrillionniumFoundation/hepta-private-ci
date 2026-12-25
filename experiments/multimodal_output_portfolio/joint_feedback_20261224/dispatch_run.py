"""Realized receipt replay. Inputs contain no scores, outcomes or person identifiers."""
from pathlib import Path
import os
import sys
import json
import time
import numpy as np
import torch

from native_dispatch import bind,decode,compress,choose,check,Q
from native_sense import bind as reader
from sense_live import prefix,gate,sha,require,read,free_column
from dispatch_table import directory,locate,pack,net_for,offer

FEES=[0,1,4]


def draw_masks(fn,rng,raw,states,index,tables):
    draws=rng.integers(0,Q,len(raw))
    result={}
    for name,law in tables.items():
        base=np.zeros(8,np.uint32)
        base[0]=Q
        arr=np.vstack((law,base))
        rows=[compress(r)for r in arr]
        choices=np.empty(len(index),np.uint8)
        costs=0
        for j,(flag,u,z) in enumerate(zip(states,index,draws,strict=True)):
            choices[j],n=choose(fn,int(flag),rows[u],int(z))
            costs+=n
        expected=(arr[index].cumsum(1)<=draws[:,None]).sum(1)
        require(np.array_equal(expected,choices) and (choices<8).all())
        result[name]=(choices,costs)
    return result


def both(net,x,t,history,keys,bank,mask,paid):
    selected=mask!=0
    n=int(selected.sum())
    if not n:
        return np.zeros(8,np.int64)
    idx=np.flatnonzero(selected)
    names,seen,inv=directory(x[selected],t)
    # On-demand control and lookup receive the very same realized coarse prefixes.
    net.blind=True
    def direct():
        start=time.perf_counter_ns()
        d=pack(net,seen,t)
        return d,time.perf_counter_ns()-start
    def cached():
        start=time.perf_counter_ns()
        loc=locate(keys,names)
        table=bank[loc].copy()
        absent=loc<0
        if absent.any():
            table[absent]=pack(net,seen[absent],t)
        return table,absent,time.perf_counter_ns()-start
    if history%2:
        a,c0=direct()
        v,miss,c1=cached()
    else:
        v,miss,c1=cached()
        a,c0=direct()
    net.blind=False
    require(np.array_equal(a,v))
    m=mask[idx]
    before=paid["link"][idx]
    orders=paid["order"][before]
    motion=paid["physical"][before,2]
    def deliver(alt):
        text=paid["text"][before].copy()
        rgb=paid["physical"][before].copy()
        which=(m&1)>0
        text[which]=alt[inv[which],:43]
        for j in (0,1):
            which=(m&(2<<j))>0
            rgb[which,j]=alt[inv[which],43+j]
        return orders,text,rgb
    b,d=deliver(a),deliver(v)
    require(all(np.array_equal(j,h)for j,h in zip(b,d)) and np.array_equal(motion,b[2][:,2]))
    return np.array([n,len(names),int(miss.sum()),int(miss[inv].sum()),c0,c1,
                     int((m&1!=0).sum()),int((m&4!=0).sum())])


def evaluate(home,meta,net,table,sense,fn,weights,ix,kind,rng):
    f=home/kind
    spec=meta["panels"][kind]
    n=spec["n"]
    links={v:i for i,v in enumerate(meta["codes"])}
    require(sha(f/"paid")==spec["files"]["paid"])
    # Digest above is an offline integrity check. The execution path starts here.
    counts={k:np.zeros(10,np.int64)for k in weights}
    requests=spend=missed=0
    with (f/"paid").open("rb")as st:
        for j,fee in enumerate(FEES):
            x=np.zeros((n,4,15),np.int8)
            for t in range(3):
                x[:,t]=free_column(f,spec,t)
                if t<2:
                    old=offer(net,x,t)
                    require(old["order"].shape[1]==4)
            path=prefix(x)
            permit={int(v):True for v in np.unique(path)}
            reads,r,states,bought=gate(sense,st.fileno(),path,(permit,{}),fee)
            require(reads==n and bought.all() and (states==1792-fee).all() and (r<4).all())
            spend+=fee*reads
            requests+=n
            fine=4*path+r
            lookup=np.array([links.get(v,-1)for v in fine])
            missed+=int((lookup<0).sum())
            rules={name:arr[ix,j]for name,arr in weights.items()}
            masks=draw_masks(fn,rng,r,states,lookup,rules)
            for k,(mask,calls)in masks.items():
                counts[k][8:]+=calls,int((mask!=0).sum())
            for t in (2,3):
                if t==3:
                    x[:,t]=free_column(f,spec,t)
                value=x.copy()
                value[:,2,12]=(r//2).astype(np.int8)*2-1
                value[:,2,13]=(r%2).astype(np.int8)*2-1
                paid=offer(net,value,t)
                for k,(mask,_)in masks.items():
                    counts[k][:8]+=both(net,x,t,ix+j+t,table[str(t)],table["alternate"+str(t)][ix],mask,paid)
    return counts,requests,spend,missed


@torch.no_grad()
def run(home,paid,path):
    started=time.monotonic()
    torch.set_num_threads(1)
    out=Path("dispatch-results.json")
    require(not out.exists())
    meta=read(home/"index.json")
    require(meta["weights"]==sha(home/"weights.pt")==read("motion-training.json")["checkpoint"] and
            meta["book"]==sha(home/"book.npz") and meta["lock"]==sha("splice-orders.json"))
    weights=torch.load(home/"weights.pt",weights_only=True,map_location="cpu")
    with np.load(home/"book.npz",allow_pickle=False) as z:
        table=dict(z)
    sense=reader(paid)
    fn=bind(path)
    policies=decode(meta)
    checks=check(fn,policies)
    rng=np.random.default_rng(5773621)
    reports={}
    totals={k:np.zeros(10,np.int64)for k in policies}
    for key in ("train","dev","train_more","dev_more"):
        agg={k:v*0 for k,v in totals.items()}
        r=np.zeros(3,np.int64)
        for i in range(12):
            net=net_for(i//2*4+2+i%2,weights,meta)
            net.blind=False
            v,n,c,u=evaluate(home,meta,net,table,sense,fn,policies,i,key,rng)
            r+=[n,c,u]
            for k,q in v.items():
                agg[k]+=q
                totals[k]+=q
        reports[key]=dict(numbers=r.tolist(),details={k:x.tolist()for k,x in agg.items()})
        print(key,r,agg["fixed"],time.monotonic()-started,flush=True)
    names=["DISPATCH.md","dispatch.py","dispatch.hia","dispatch-build.json","native_dispatch.py",
           "dispatch_table.py","dispatch_run.py","native_sense.py","sense_live.py","sense_batch.py",
           "sense-build.json","motion-training.json","splice-orders.json"]
    with out.open("x")as f:
        json.dump(dict(sources={k:sha(k)for k in names},checks=checks,reports=reports,
                  table={k:meta[k]for k in ("book","bytes","data_bytes","sizes","seconds")},
                  totals={k:v.tolist()for k,v in totals.items()},seconds=time.monotonic()-started),
                  f,indent=2,sort_keys=True,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]),Path(sys.argv[1]),Path(sys.argv[2]))
