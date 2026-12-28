"""Pair a native ten-cell byte learner with the frozen sparse route replay."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_fused import Fused,PIN,train_words
from utf8_native_sparse import Sparse,encode,PIN as OLD
from utf8_native_switch import header
from utf8_native_switch_trial import condition
from utf8_suffix import JOINED
from utf8_switch_control import dataset
from utf8_switch_live import router

OLD_TRIAL="01cb9e0497a4df2428cb5fc1087829d8fa68c6005692287c8d44d55d5665ce1e"


def compare(old,new):
    before=np.frombuffer(old,dtype="<u8").reshape(-1,8)
    after=np.frombuffer(new,dtype="<u8").reshape(-1,8)
    require(before.shape==after.shape and len(before)>0,"shape")
    metadata=np.sum(before[:,4:]!=after[:,4:],axis=0)
    require(not metadata.any(),"discrete fields "+str(metadata))
    a=before[:,:4].view("<f8")
    b=after[:,:4].view("<f8")
    require(np.all((b>0)&(b<=1.000000000001)) and (a>0).all(),"mass")
    worst=np.max(np.abs(np.log2(b)-np.log2(a)),axis=0)
    require(np.all(worst<1e-8),"log2 error "+str(worst))
    return worst,float(np.log2(b[:,0]).sum()),int(after[:,7].sum())


def compare_mode(native,sparse,training,d,edges,table,mode,prior):
    n=len(d["x"])
    reset=np.zeros(n,dtype="<u8")
    reset[d["start"]]=1
    symbols=d["x"].astype("<u8")
    events=list(zip(reset.tolist(),symbols.tolist(),strict=True))
    data=(symbols+256*reset).tobytes()
    probs=condition(d,d["start"]).tolist()
    # Use the original batch boundaries packet comparability. Always
    # start at a reset and preserve the complete order of the old receipt.
    starts=list(map(int,d["start"][::640]))+[n]
    old=sha256()
    new=sha256()
    incoming=sha256()
    previous=sha256()
    chunks=[]
    visits=0
    maxima=np.zeros(4)
    bits=[]
    for idx,(i,j) in enumerate(zip(starts[:-1],starts[1:],strict=True)):
        payload=header(j-i,mode,edges,table)+training+data[8*i:8*j]
        pack,work=encode(j-i,mode,edges,table,events[i:j],lambda r,c:probs[i+r][c])
        incoming.update(payload)
        previous.update(pack)
        results={}
        elapsed={}
        for name,k,src in [("new",native,payload),("old",sparse,pack)][::1-2*(idx%2)]:
            rc,out,t=k.invoke(src,j-i)
            require(rc==0,f"{name} {mode}/{idx} rc {rc}")
            results[name]=out
            elapsed[name]=t
        delta,logp,count=compare(results["old"],results["new"])
        require(count==work["visits"],"visits")
        visits+=count
        maxima=np.maximum(maxima,delta)
        bits.append(-logp)
        old.update(results["old"])
        new.update(results["new"])
        chunks.append(dict(n=j-i,wire=len(payload),old_wire=len(pack),ns=elapsed))
        print(mode,idx,j-i,count,delta.tolist(),flush=True,file=sys.stderr)
    require(old.hexdigest()==prior["outputs"] and previous.hexdigest()==prior["sparse"]
            and visits==prior["tally"]["visits"],"prior")
    return dict(mode=mode,requests=len(d["n"]),events=n,native_inputs=incoming.hexdigest(),
                outputs=new.hexdigest(),old=old.hexdigest(),visits=visits,maximum_bits=maxima.tolist(),
                mean_bits=sum(bits)/n,samples=chunks)


def run(image,old,report,path,*args):
    baseline=checked(report,OLD_TRIAL)
    seq,detail=prepare(*args)
    training=train_words([seq[i] for i in JOINED])
    edges,table=router(seq)
    d=dataset(path)
    kernel=Fused(image)
    previous=Sparse(old)
    return dict(image=PIN,prior=OLD,train_bytes=len(training),training=sha256(training).hexdigest(),
                cells=[detail[j]["text"] for j in JOINED],edges=digest(edges.tolist()),
                votes=digest(sorted(table.items())),
                runs=[compare_mode(kernel,previous,training,d,edges,table,j,b)
                      for j,b in enumerate((baseline["plans"]["main"],baseline["plans"]["alt"]))])


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
