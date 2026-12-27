"""Fit stacked lexical experts, replay free and demonstrated states, and remove a source."""
import json
import os
from pathlib import Path
import numpy as np
from threadpoolctl import threadpool_info
from .model import clock
from .archive import need
from .fit import save
from .score import count
from .lexical import layout,local
from .lexical_run import read,replay,RULES
from .events import identity
from .stack import history,advance,signals,design,cross,packets,stamp,readout


def examine(test,z,w,r,mode):
    matrix,width,y,prev,t,_ = z
    sizes = test["sizes"]
    n = len(sizes)
    k = r.shape[1]
    sig = signals(w,matrix,width)
    past = history(sizes,y,k)
    forced = design(w,sig,t,prev,*past.T,mode)@r
    given = forced.argmax(axis=1).astype(np.int32)
    hit = (y==0)|(forced[:,1:].argmax(axis=1)+1==y)
    offsets = sizes.cumsum()-sizes
    ready = np.full(n,k,np.int32)
    last = ready.copy()
    gap = np.full(n,3,np.int32)
    free = np.full(len(y),-1,np.int32)
    live = np.ones(n,bool)
    for j in range(max(sizes)):
        u = np.flatnonzero(sizes>j)
        ix = offsets[u]+j
        f = tuple(a[ix] for a in sig)
        d = design(w,f,t[ix],ready[u],last[u],gap[u],mode)
        out = (d@r).argmax(axis=1)
        need(np.all(~live[u]|(out==given[ix])),"prefix")
        free[ix] = out
        live[u] &= out==y[ix]
        ready[u] = out
        last[u],gap[u] = advance(last[u],gap[u],out)
    a,b = (count(test,v,np.ones(n,bool),k) for v in (free,given))
    bound = int(np.logical_and.reduceat(hit,offsets).sum())
    need(sum(live)==a["complete"]==b["complete"]<=bound,"rank bound")
    return dict(free=a,given=b,rank=bound)


def train(z,h,k,msg,mode):
    eq,down,w = cross(z,h,k,msg,mode)
    r = readout(list(eq.values()))
    return eq,down,w,r


def rebuild(data,k,keys):
    keep = np.isin(data["shard"],keys)
    choose = np.repeat(keep,data["sizes"])
    ptr = data["ptr"]
    lengths = np.diff(ptr)
    filtered = dict(shard=data["shard"][keep],sizes=data["sizes"][keep],y=data["y"][choose],
                    indices=data["indices"][np.repeat(choose,lengths)],
                    ptr=np.r_[0,np.cumsum(lengths[choose])])
    z = layout(filtered,k,False)
    h = history(filtered["sizes"],z[2],k)
    msg,_ = packets(z,h,k,keys)
    _,_,w,r = train(z,h,k,msg,"main")
    return stamp(w,r)


def run(root):
    need(all(r["num_threads"]==1 for r in threadpool_info()),"threads")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    old = json.loads((root/"lexical.json").read_bytes())
    a,ta = read(root,"train",labels,old["train"])
    b,tb = read(root,"test",labels,old["test"])
    k = len(labels)
    z,prep = clock(layout,a,k,False)
    v = layout(b,k,False)
    h,hcost = clock(history,a["sizes"],z[2],k)
    (msg,sizes),local_ns = clock(packets,z,h,k,range(8))
    ns = dict(loading=[ta,tb],layout=prep,history=hcost,first=local_ns,fit={},inference={})
    info = dict(first=sizes,train=old["train"],test=old["test"],fits={},checks={},scores={})
    past = json.loads((root/"test.json").read_bytes())["groups"]["all"]["models"]
    bp = [r["free"] for name,r in past.items() if name.startswith(("skip8_","plain8_"))]
    need(len(bp)==6,"BP")
    def record(name,w,r,mode):
        s,ns["inference"][name] = clock(examine,b,v,w,r,mode)
        u = s["free"]
        s["model"] = stamp(w,r)
        s["gates"] = [all(u["complete"]>p["complete"] for p in bp),
                      all(u["hits"]>=p["hits"] for p in bp),
                      all(u["false_call"]<=p["false_call"] for p in bp)]
        info["scores"][name] = s
        print(name,*[u[key] for key in ("complete","hits","false_call","correct")],s["rank"],s["gates"],flush=True)
        return s
    for mode in ("main","no_memory","no_terms","self"):
        (eq,down,w,r),ns["fit"][mode] = clock(train,z,h,k,msg,mode)
        info["fits"][mode] = dict(down=down,second=sum(q[2] for q in eq.values()),
            width=len(r),persist=sum(u.nbytes for u in (w[0][0],w[0][1],w[1],r,w[0][2][0,0])))
        s = record(mode,w,r,mode)
        if mode!="main":
            continue
        ref = old["rows"]["full"]
        need(identity(*w[0])==ref["trained"],"lexical")
        baseline = replay(b,v,w[0],RULES["main"])
        need(all(u==ref["scores"]["main"][j] for j,u in baseline.items()),"old metrics")
        for i in range(8):
            n = sum(msg.values())-msg[i]
            need(np.array_equal(n,sum(val for j,val in msg.items() if i!=j)),"held source")
            need(np.array_equal(n[:-4*k*(k+1)],local(z,z[-1]!=i,k)),"cold statistics")
        for strength in (1,64):
            record("ridge"+str(strength),w,readout(list(eq.values()),strength),mode)
        rev = readout(list(eq.values())[::-1])
        check = examine(b,v,w,rev,mode)
        checks = info["checks"]
        checks["reverse"] = dict(error=float(abs(r-rev).max()),match=check["free"]==s["free"] and check["given"]==s["given"])
        keep = {j:t for j,t in msg.items() if j}
        (_,_,kept,rr),ns["remove"] = clock(train,z,h,k,keep,mode)
        cold,ns["cold"] = clock(rebuild,a,k,list(keep))
        need(stamp(kept,rr)==cold,"both layers")
        checks["rebuilt"] = cold
        stale = readout([val for j,val in eq.items() if j])
        checks["stale_error"] = float(abs(rr-stale).max())
        record("rebuilt",kept,rr,mode)
        record("stale",kept,stale,mode)
    save(root,"stack.json",info)
    save(root,"stack_ns.json",ns)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
