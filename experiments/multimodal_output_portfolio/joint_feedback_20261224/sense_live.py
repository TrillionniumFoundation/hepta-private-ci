"""Receipt first, single realized path per request. This module takes no scoring data."""
import os
from pathlib import Path
from types import SimpleNamespace
import time
from hashlib import sha256
import sys
import json

import numpy as np
import torch
from demand import Buyer,PRICES
from native_sense import bind,test
from sense import REJECT,ABSENT,PENDING,MUTE,SEND,DEN
from verify_spoken import require,read
from verify_ewt import sha

MODELS=[i for i in range(24)if i%4>=2]


def load_maps(plan):
    def decode(code,n):
        data=np.frombuffer(bytes.fromhex(code),np.uint8).reshape(36,-1)
        return np.unpackbits(data,axis=1,count=n).astype(bool)
    out={}
    coarse,fine=plan["codes"]
    for j in PRICES:
        row=plan["plans"][str(j)]
        c=decode(row["pay"],len(coarse))
        f=decode(row["send"],len(fine))
        for i in MODELS:
            out[i,j]=dict(zip(coarse,c[i])),dict(zip(fine,f[i]))
    return out


def net_for(index,weights,meta):
    p=SimpleNamespace(scale=torch.tensor(meta["scale"]),start=torch.tensor(meta["start"]))
    net=Buyer(p,"cpu")
    for k,v in list(net.named_parameters()):
        setattr(net,k,torch.nn.Parameter(weights[k][index:index+1].clone(),requires_grad=False))
    net.hcsn=net.hcsn[index:index+1]
    net.size=1
    net.eval()
    return net


def free_column(source,ref,t):
    f=source/f"t{t}"
    raw=f.read_bytes()
    require(sha256(raw).hexdigest()==ref["files"][f.name] and len(raw)==15*ref["n"])
    v=np.frombuffer(raw,np.int8).reshape(-1,15)
    require(not (t==2 and v[:,12:14].any()))
    return v


def offer(net,x,t):
    available=x[:,:t+1]
    # Deduplicate only the histories realized by this model at this price.
    _,idx,inv=np.unique(available.reshape(len(x),-1),axis=0,return_index=True,return_inverse=True)
    v=np.zeros((len(idx),4,15),np.float32)
    v[:,:t+1]=available[idx]
    q,z,p=net.deliver(SimpleNamespace(features=torch.from_numpy(v)),True,"on")
    lots=q[0,:,t]*2**24
    require(torch.equal(lots.trunc(),lots))
    return dict(order=lots.numpy().astype(np.uint32),text=z[0,:,t].numpy(),physical=p[0,:,t].numpy(),
                link=inv.astype(np.uint16))


def stage02(net,folder,ref):
    n=ref["n"]
    x=np.zeros((n,4,15),np.int8)
    offers=[]
    for t in (0,1):
        x[:,t]=free_column(folder,ref,t)
        offers.append(offer(net,x,t))
    return x,offers


def prefix(x):
    u=x[:,0,:4].argmax(1)
    for t in range(3):
        color=x[:,t,4:8]@[1,2,4,8]
        bit=x[:,t,12+t]>0
        u=32*u+2*color+bit
    return u


def gate(fn,fd,history,payment,fee):
    raw=np.full(len(history),ABSENT,np.uint8)
    states=np.empty(len(history),np.uint16)
    bought=np.zeros(len(history),bool)
    reads=0
    buy,route=payment
    for k,c0 in enumerate(history):
        c=int(c0)
        first=fn(DEN,fee,int(buy.get(c,False)),ABSENT)
        if first==MUTE+DEN:
            states[k]=first
            continue
        require(first==PENDING+DEN-fee)
        value=os.pread(fd,1,k)
        reads+=1
        bought[k]=True
        require(len(value)==1 and value[0]<4)
        fine=value[0]
        second=fn(first,0,int(route.get(4*c+fine,True)),fine)
        require(second in (MUTE+DEN-fee,SEND+DEN-fee))
        if second>=SEND:
            raw[k]=fine
        states[k]=second
    return reads,raw,states,bought


def record(out,offers,**more):
    data={k+str(t):v for t,h in enumerate(offers)for k,v in h.items()}
    with out.open("xb")as stream:
        np.savez(stream,**data,**more)
    return sum(len(v["order"])for v in offers)


def rejection(fn,fd,c):
    # A closed descriptor makes accidental attempted reads observable.
    missed={c:False},{}
    reads,raw,states,bought=gate(fn,-1,[c],missed,1)
    require(reads==0 and raw[0]==ABSENT and states[0]==MUTE+DEN and not bought[0])
    try:
        gate(fn,-1,[c],({c:True},{}),1)
    except OSError:
        return True
    raise AssertionError("read refusal not propagated")


def one(fn,net,maps,i,source,ref,folder,early):
    x,start=stage02(net,source,ref)
    n=len(x)
    first=record(folder/(str(i)+"-start.npz"),start)
    r=dict(early=first,attempts=0,paid=0,used=0,units=0,later=0)
    if early:
        return r
    x[:,2]=free_column(source,ref,2)
    known=prefix(x)
    fd=None
    try:
        for price in PRICES:
            if fd is None:
                fd=os.open(source/"paid",os.O_RDONLY)
            # History excludes the fourth observation even when sharing a batch of price scenarios.
            reads,raw,states,bought=gate(fn,fd,known,maps[i,price],price)
            live=raw!=ABSENT
            path=x.copy()
            path[live,2,12]=2*(raw[live].astype(int)//2)-1
            path[live,2,13]=2*(raw[live].astype(int)%2)-1
            third=offer(net,path,2)
            path[:,3]=free_column(source,ref,3)
            last=offer(net,path,3)
            require(np.all(live<=bought) and int(bought.sum())==reads)
            r["attempts"]+=n
            r["paid"]+=reads
            r["used"]+=int(live.sum())
            r["units"]+=price*reads
            r["later"]+=record(folder/f"{i}-{price}.npz",[third,last],bought=bought,used=live,state=states)
        require(rejection(fn,fd,int(known[0])))
    finally:
        if fd is not None:
            os.close(fd)
    return r


@torch.no_grad()
def run(home,library,early):
    t=time.monotonic()
    torch.set_num_threads(1)
    src=home/"free"
    meta=read(src/"index.json")
    mode="early"if early else "full"
    out=home/mode
    out.mkdir(mode=0o700)
    require(sha(src/"weights.pt")==meta["weights"])
    states=torch.load(src/"weights.pt",map_location="cpu",weights_only=True)
    models={i:net_for(i,states,meta)for i in MODELS}
    maps=load_maps(meta)
    fn=bind(library)
    tests=test(fn)
    panels={}
    for key,v in meta["panels"].items():
        folder=out/key
        folder.mkdir(mode=0o700)
        rows=[one(fn,net,maps,i,src/key,v,folder,early)for i,net in models.items()]
        totals={k:sum(x[k]for x in rows)for k in rows[0]}
        totals["n"]=v["n"]
        panels[key]=totals
        print(mode,key,totals,round(time.monotonic()-t,3),flush=True)
    paths=("sense_live.py","sense.hia","sense.py","native_sense.py","sense-build.json",
           "SENSE.md","demand.py","tree_risk.py","pooled.py")
    report=dict(sources={k:sha(k)for k in paths},panels=panels,tests=tests,mode=mode,
                image=sha(library),weights=meta["weights"],seconds=time.monotonic()-t)
    with (out/"result.json").open("x")as f:
        json.dump(report,f,sort_keys=True,indent=2,allow_nan=False)


if __name__=="__main__":
    require(sys.argv[3]in ("early","full"))
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=="early")
