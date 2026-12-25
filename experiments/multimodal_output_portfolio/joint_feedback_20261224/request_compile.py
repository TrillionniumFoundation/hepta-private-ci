"""Freeze a prefix program on train, then split a reused dev draw into separate read streams."""
import os
import random
from pathlib import Path
from time import perf_counter
import lzma
import numpy as np
import torch

from request_book import (check,numbers,sha256,FIRST,ENTRY,FEES,PRICES,UNIT,ABSENT,Book)
from origin_plans import (prepare,panel,read,subset,fingerprint,Signals,digest,check_sources)
from late_eval import apply
from grid_stream import panels


def model(units,raw):
    code,train,state,meta=units
    p=panel(code,train,raw)
    net=subset(p,4,code["Origin"])
    net.load_state_dict({k:v[4:8] for k,v in state.items()})
    check(fingerprint(net)==meta["final"][4:8] and net.pick[1]==5 and
          net.prices.tolist()==list(PRICES),"selected writer")
    net.eval()
    return p,net,Signals(p)


def tokens(p,s):
    x=p.features.numpy()[p.tree.raw[-1]]
    mask=(x[:,:,4:8]@[1,2,4,8]).astype(int)
    a=mask*2+s.bit.astype(int)
    a[:,0]+=32*x[:,0,:4].argmax(1)
    b=2*(x[:,2,12]>0)+(x[:,2,13]>0)
    return a,b


@torch.no_grad()
def compile_writer(units,path):
    p,net,s=model(units,units[1])
    rules=read("origin-plans.json")
    check_sources(rules)
    check(rules["fits"][5]==[6101,"paired","learned","recursive"] and s.codes==rules["codes"],"shop")
    plans,missing=apply(rules,s,"plans")
    check(missing==[0,0],"train gates")
    buy=[]
    suppress=[]
    for row in plans:
        pay,passed=row["optional"]
        buy.append(sorted(np.asarray(s.codes[0])[pay[5]].tolist()))
        suppress.append(sorted(np.asarray(s.codes[1])[~passed[5]].tolist()))
    a,b=tokens(p,s)
    a=a[p.tree.first]
    check(len(a)==984 and len(np.unique(a,axis=0))==256,"training domain")
    saved=p.features.clone()
    table={}
    net.stored=net.coarse(p,True,"on")
    for k in (4,0,1,2,3):
        net.blind=k==4
        if not net.blind:
            p.features[:,2,12:14]=torch.tensor([2*(k//2)-1,2*(k%2)-1])
        orders,z,levels=net.deliver(p,True,"on")
        lots=orders[1]*net.prices*(UNIT//16)
        check(torch.equal(lots,lots.floor()) and torch.equal(orders,net.stored[0]),"integer trades")
        for i,case in enumerate(a):
            u=0
            for t,x in enumerate(case):
                u=32*u+int(x)
                key=t,u,k if t>=2 else ABSENT
                row=ENTRY.pack(*key,*lots[i,t].long().tolist(),*z[1,i,t].tolist(),
                               *(levels[1,i,t]-p.start).tolist())
                check(table.setdefault(key,row)==row,"filtration")
    p.features=saved
    net.stored=None
    meta=numbers(dict(fees=FEES,buy=buy,suppress=suppress))
    raw=lzma.compress(meta+b"\n"+b"".join(table[x] for x in sorted(table)))
    exclusive(path/"orders79.xz",raw)
    book=Book(path/"orders79.xz")
    check(len(book.table)==len(table),"round trip")
    return dict(prefixes=[sum(k[0]==j for k in table) for j in range(4)],bytes=len(raw),
                train=len(units[1]),compiled=digest(path/"orders79.xz"),weight=units[-1]["final"][5],
                plan=digest("origin-plans.json"),fit=rules["fits"][5],new_combinations=256*4-984)


def sample():
    x,g=panels(Path(os.environ["GRID_ROOT"]))["dev"]
    rng=random.Random(7991)
    ix=[]
    for i in np.unique(g):
        ix.extend(rng.sample(np.flatnonzero(g==i).tolist(),21))
    rng.shuffle(ix)
    check(len(x)==3072 and len(set(ix))==84,"draw")
    return x[ix]


def exclusive(path,raw):
    with path.open("xb") as f:
        f.write(raw)


@torch.no_grad()
def stage(units,path):
    p,net,s=model(units,sample())
    a,b=tokens(p,s)
    init=net.initial(p)[1]
    exclusive(path/"first79.bin",b"".join(FIRST.pack(int(v),*x.tolist()) for v,x in zip(a[:,0],init)))
    for j in (1,2,3):
        exclusive(path/("beat79-%d.bin"%j),a[:,j].astype(np.uint8).tobytes())
    exclusive(path/"paid79.bin",b.astype(np.uint8).tobytes())


def run(folder):
    os.umask(0o077)
    folder.mkdir(mode=0o700)
    t=perf_counter()
    units=prepare()
    info=compile_writer(units,folder)
    info["compile_seconds"]=perf_counter()-t
    t=perf_counter()
    stage(units,folder)
    info["sample_seconds"]=perf_counter()-t
    info["inputs"]={x.name:digest(x) for x in sorted(folder.iterdir())}
    print(info,flush=True)
    exclusive(folder/"manifest.json",numbers(info))


if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
