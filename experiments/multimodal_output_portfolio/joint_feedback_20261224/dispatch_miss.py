"""Measure and remove cold row arithmetic differences with fixed padded history widths."""
from types import SimpleNamespace
from pathlib import Path
import torch
import numpy as np
import os
import json

from dispatch_table import directory,locate,net_for,free_column,pack,require,read,sha


def padded(net,x,t,width):
    # Keep unused rows at the zero history; no future observations.
    value=np.empty((len(x),45),np.float32)
    for lo in range(0,len(x),4*width):
        y=x[lo:lo+4*width]
        v=np.zeros((4*width,4,15),np.float32)
        v[:len(y),:t+1]=y[:,:t+1]
        batch=torch.from_numpy(v.reshape(4,width,4,15))
        encode=net.encode
        def chosen(view):
            require(view.shape==batch.shape)
            return encode(batch)
        net.encode=chosen
        try:
            _,z,p=net.deliver(SimpleNamespace(features=batch[0]),True,"on")
        finally:
            net.encode=encode
        value[lo:lo+len(y)]=torch.cat((z[:,:,t],p[:,:,t,:2]),-1).flatten(0,1)[:len(y)].numpy()
    return value


@torch.no_grad()
def run(home):
    torch.set_num_threads(1)
    dest=Path("dispatch-miss.json")
    require(not dest.exists())
    meta=read(home/"index.json")
    require(sha(home/"book.npz")==read("dispatch-results.json")["table"]["book"] and
            sha(home/"weights.pt")==read("motion-training.json")["checkpoint"])
    w=torch.load(home/"weights.pt",weights_only=True,map_location="cpu")
    with np.load(home/"book.npz",allow_pickle=False) as a:
        table=dict(a)
    result={}
    for t in (2,3):
        spec=meta["panels"]["train"]
        x=np.zeros((spec["n"],4,15),np.int8)
        for j in range(t+1):
            x[:,j]=free_column(home/"train",spec,j)
        keys,source,_=directory(x,t)
        require(np.array_equal(keys,table[str(t)]))
        choices={}
        for width in (1,2,4,8,16,len(keys)//4):
            errors=np.zeros(3)
            affected=np.zeros(3,int)
            total=0
            for i in range(12):
                model=net_for(i//2*4+2+i%2,w,meta)
                model.blind=True
                ref=table["alternate"+str(t)][i]
                trial=padded(model,source,t,width)
                require(np.array_equal(padded(model,source[:1],t,width),trial[:1]) or width==1)
                if width==1:
                    require(np.array_equal(pack(model,source[:1],t),padded(model,source[:1],t,1)))
                u=abs(trial-ref)
                change=np.column_stack((u[:,:43].max(1),u[:,43:]))
                errors=np.maximum(errors,change.max(0))
                affected+=(change>0.).sum(0)
                total+=len(u)
            choices[str(width)]=dict(maximum=errors.tolist(),changed=affected.tolist(),rows=total)
            print(t,width,affected,errors,flush=True)
        result[str(t)]=choices
    paths=["dispatch_miss.py","sense_batch.py","dispatch_table.py","dispatch-results.json"]
    with dest.open("x")as f:
        json.dump(dict(sources={k:sha(k)for k in paths},cases=result),f,indent=2,sort_keys=True)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["TABLE_HOME"]))
