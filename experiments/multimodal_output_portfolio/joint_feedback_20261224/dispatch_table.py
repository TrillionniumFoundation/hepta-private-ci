"""Coarse blind proposal table, built from training inputs with future features absent."""
from hashlib import sha256
from pathlib import Path
import json
import os
import shutil
import time
import numpy as np
import torch

from sense_batch import net_for,offer
from sense_live import free_column,require,read,sha


def add(x,t):
    v=x[:,t]
    coarse=v[:,4:8]@[1,2,4,8]
    return 32*coarse+(v[:,12:15]+1)@[1,3,9]


def keys(x,t):
    # Each dated character mask and the three public signed flags are encoded
    # separately. Also retain the command. Private slot must remain empty.
    require(len(x)>0 and 2<=t<=3 and not x[:,2,12:14].any())
    v=x[:,0,:4].argmax(1).astype(np.int64)
    for j in range(t+1):
        v=v*512+add(x,j)
    _,ix,u=np.unique(v,return_index=True,return_inverse=True)
    require(np.array_equal(x[ix[u],:t+1],x[:,:t+1]))
    return v


def directory(x,t):
    code=keys(x,t)
    unique,index,inv=np.unique(code,return_index=True,return_inverse=True)
    return unique,x[index],inv


def locate(book,query):
    p=book.searchsorted(query)
    q=np.minimum(len(book)-1,p)
    return np.where(book[q]==query,q,-1)


def pack(net,x,t):
    d=offer(net,x,t)
    v=np.column_stack((d["text"],d["physical"][:,:2]))
    return v[d["link"]]


@torch.no_grad()
def run(root,source,home):
    t0=time.monotonic()
    torch.set_num_threads(1)
    home.mkdir(exist_ok=False,mode=0o700)
    info=read(source/"index.json")
    path=root/"motion-weights.pt"
    require(sha(path)==read("motion-training.json")["checkpoint"])
    shutil.copyfile(path,home/"weights.pt")
    weights=torch.load(path,weights_only=True,map_location="cpu")
    z=read("splice-orders.json")
    require(sha("splice.py")==z["sources"]["splice.py"])
    orders={k:z["orders"][k]for k in ("base","fixed","robust","hard")}
    meta=dict(start=info["start"],scale=info["scale"],codes=z["codes"][1],orders=orders,
              panels=info["panels"],weights=sha(path),lock=sha("splice-orders.json"))
    for name in meta["panels"]:
        shutil.copytree(source/name,home/name)
    x=np.zeros((meta["panels"]["train"]["n"],4,15),np.int8)
    table={}
    sizes=[]
    for t in range(4):
        x[:,t]=free_column(home/"train",meta["panels"]["train"],t)
        if t<2:
            continue
        u,v,_=directory(x,t)
        table[str(t)]=u
        val=[]
        for i in range(12):
            net=net_for(i//2*4+2+i%2,weights,meta)
            net.blind=True
            val.append(pack(net,v,t))
        table["alternate"+str(t)]=np.stack(val)
        sizes.append(len(u))
    with (home/"book.npz").open("xb")as h:
        np.savez(h,**table)
    meta.update(book=sha(home/"book.npz"),sizes=sizes,bytes=(home/"book.npz").stat().st_size,
                data_bytes=sum(v.nbytes for v in table.values()),seconds=time.monotonic()-t0)
    with (home/"index.json").open("x")as h:
        json.dump(meta,h,allow_nan=False)
    print("book",sizes,meta["bytes"],meta["seconds"])


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]),Path(os.environ["SENSE_HOME"])/"free",Path(os.environ["TABLE_HOME"]))
