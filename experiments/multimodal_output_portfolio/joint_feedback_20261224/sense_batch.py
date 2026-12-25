"""Keep a four-row batch of realized histories with a common model. Pad only the final incomplete group."""
import os
from pathlib import Path
import sys
import torch
import numpy as np
from types import SimpleNamespace

import sense_live as live

original=live.net_for


def net_for(index,weights,meta):
    net=original(index,weights,meta)
    for k,v in list(net.named_parameters()):
        setattr(net,k,torch.nn.Parameter(v.repeat(4,*([1]*(v.ndim-1))),requires_grad=False))
    net.hcsn=net.hcsn.repeat(4,1,1)
    net.size=4
    return net


def offer(net,x,t):
    available=x[:,:t+1]
    _,idx,inv=np.unique(available.reshape(len(x),-1),axis=0,return_index=True,return_inverse=True)
    n=len(idx)
    size=(n+3)//4
    v=np.zeros((4*size,4,15),np.float32)
    v[:n,:t+1]=available[idx]
    # Program.deliver expects an expandable feature view. It reads the model-specific
    # histories only in encode. Each live lane has a distinct realized prefix.
    batch=torch.from_numpy(v.reshape(4,size,4,15))
    encode=net.encode
    def chosen(view):
        live.require(view.shape==batch.shape)
        return encode(batch)
    net.encode=chosen
    try:
        q,z,p=net.deliver(SimpleNamespace(features=batch[0]),True,"on")
    finally:
        net.encode=encode
    def select(a):
        return a[:,:,t].flatten(0,1)[:n]
    lots=select(q)*2**24
    live.require(torch.equal(lots,lots.trunc()))
    return dict(order=lots.numpy().astype(np.uint32),text=select(z).numpy(),
                physical=select(p).numpy(),link=inv.astype(np.uint16))


def run(home,path,mode):
    live.require(mode in ("early","full"))
    pair=live.net_for,live.offer
    live.net_for,live.offer=net_for,offer
    try:
        live.run(home,path,mode=="early")
    finally:
        live.net_for,live.offer=pair


if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
