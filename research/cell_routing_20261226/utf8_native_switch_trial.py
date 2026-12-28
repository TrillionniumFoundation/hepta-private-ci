"""Replay the frozen event streams. Scores and counts are read from the HIA output."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_native_switch import Switch,compare,header,PIN
from utf8_route_switch import base,vote
from utf8_switch_control import dataset
from utf8_switch_live import ALT,MAIN,router


def condition(data,at):
    prefixes=np.column_stack((data["f"],data["h"]))
    d=np.diff(prefixes,axis=0,prepend=np.zeros((1,11)))
    d[at]=prefixes[at]
    return np.exp2(-np.hstack((d,data["s"])))


def run_mode(kernel,d,edges,table,mode,cfg):
    n=len(d["x"])
    rows=np.empty((n,23),dtype="<u8")
    rows[:,0]=0
    rows[d["start"],0]=1
    rows[:,1]=d["x"]
    rows[:,2:].view("<f8")[:]=condition(d,d["start"])
    bits=base(d,edges,cfg.plan)
    choice=vote(d,table,cfg.width,cfg.minimum)
    active=(bits[3]>=d["row"][:,None])@(1<<np.arange(10))
    starts=list(d["start"][::640])+[n]
    elapsed=[]
    values=[]
    source=sha256()
    for i,j in zip(starts[:-1],starts[1:],strict=True):
        chunk=header(int(j-i),mode,edges,table)+rows[i:j].tobytes()
        source.update(chunk)
        out,t=compare(kernel,chunk,int(j-i),mode,edges,table)
        elapsed.append(t)
        values.append(out)
    raw=b"".join(values)
    result=np.frombuffer(raw,dtype="<u8").reshape(n,8)
    pred=result[:,:4].view("<f8")
    mask,gate,after,visits=result[:,4:].T
    require(np.isfinite(pred).all() and (pred[:,:3]>0).all() and (pred<=1.+1.e-13).all(),"valid")
    require(np.array_equal(mask,active) and np.array_equal(gate,choice),"routing")
    more=np.flatnonzero(rows[1:,0]==0)
    require(np.array_equal(after[more],mask[more+1]) and np.all(after>0) and
            np.all((after&mask)==after),"nested")
    require(np.all((visits>=1)&(visits<=10)),"visits")
    old=d["ref"][:,mode]
    total=np.add.reduceat(visits,d["start"])
    score=-np.add.reduceat(np.log2(pred[:,0]),d["start"])
    diff=float(np.abs(score-old[:,0]).max())
    dev=float(np.abs(np.log2(pred[:,1])+bits[1]).max())
    require(np.array_equal(total,old[:,1]) and diff<1.e-8 and dev<1.e-8,"old streams")
    require(np.all(score<=np.minimum(bits[0][d["end"]]+1,d["f"][d["end"]]+2)+1.e-8),"guard")
    extra=int(sum(int(m)&(1<<int(g))==0 and g<10 for m,g in zip(mask,gate,strict=True)))
    require(int(total.sum())==int(bits[2].sum())+extra,"extra")
    return dict(mode=mode,events=n,phrases=len(score),visits=int(total.sum()),extra=extra,
        gate_histogram=np.bincount(choice,minlength=11).tolist(),max_base_error_bits=dev,
        max_score_error_bits=diff,inputs=source.hexdigest(),outputs=sha256(raw).hexdigest(),
        native_ns=elapsed)


def run(image,path,*args):
    seq,_=prepare(*args)
    edges,table=router(seq)
    data=dataset(path)
    kernel=Switch(image)
    result={}
    for j,(name,cfg) in enumerate((("main",MAIN),("alt",ALT))):
        result[name]=run_mode(kernel,data,edges,table,j,cfg)
        print(name,result[name]["visits"],file=sys.stderr,flush=True)
    return dict(image=PIN,edges=digest(edges.tolist()),votes=digest(sorted(table.items())),plans=result)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
