"""Package derived public rows into one-shot local jobs. No dialogue or file keys in jobs."""
from pathlib import Path
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .node import Q,D,K,envelope,pack,check,unpack
from .fit import bp,digest,hidden,pack as blocks
from .score import HERE
from .source import get,need,inputs


def vector(z,y):
    g=z.T@z
    c=z.T@np.eye(K)[y]
    raw=pack([int(v) for i in range(D) for v in [*g[i,i:],*c[i]]])
    need(check(unpack(raw))==len(z))
    return raw


def chunks(items,count):
    # Balanced by number of complete dialogues. Preserve the order within each batch.
    for j in range(count):
        v=items[j::count]
        yield np.concatenate([a for a,t in v]),np.concatenate([t for a,t in v]),[len(t) for a,t in v]


def jobs(out):
    for kind,doc in [("train","train"),("test","holdout")]:
        need(json.loads((out/kind/"manifest.json").read_bytes())==
             json.loads((HERE/(doc+".json")).read_bytes()))
    train=blocks(out,0)
    b,w=bp(train[:8],41)
    expected=json.loads((HERE/"stream.json").read_bytes())["41"]["prefix"]["8"]["still"]
    need(digest((b,w))==expected["digest"])
    initial=np.vstack([hidden(x,b)*Q for x,y in train[:8]])
    target=np.concatenate([y for x,y in train[:8]])
    prior=envelope("prior",vector(initial,target))
    all_parts={}
    seen=set()
    for kind,index,n in [("source",range(8,16),4),("consume",range(16,20),2)]:
        seen.update(k for i in range(8) for k in get(out,i)["keys"])
        items=[]
        for j in index:
            v=get(out,j)
            x,y=inputs(v,0)
            z=hidden(x.astype(float),b)*Q
            for k,a,c in zip(v["keys"],v["offset"][:-1],v["offset"][1:],strict=True):
                if kind=="source" or k not in seen:
                    items.append((z[a:c],y[a:c]))
                seen.add(k)
        if kind=="consume":
            need(len(items)==4700 and sum(len(y) for x,y in items)==46987)
        for i in range(5):
            for j,(h,t,counts) in enumerate(chunks(items[i::5],n)):
                name=f"{kind}{i}_{j}"
                wire=(h.astype("<i2").tobytes() if kind=="consume" else
                      np.rec.fromarrays([h[:,k] for k in range(D)]+[t],
                          formats=["<i2"]*D+["u1"]).tobytes())
                req=dict(kind=kind,node=i,name=name,job=envelope(name,wire))
                all_parts[name]=(req,h,t,counts)
    return prior,all_parts


def store(out,dest):
    dest.mkdir()
    prior,parts=jobs(out)
    (dest/"prior").write_text(json.dumps(prior))
    for name,(req,h,t,counts) in parts.items():
        (dest/name).write_text(json.dumps(req,separators=(",",":")))
        np.savez(dest/(name+".npz"),x=h,y=t,counts=counts)
        print(name,len(t),(dest/name).stat().st_size,flush=True)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        store(*map(Path,sys.argv[1:]))
