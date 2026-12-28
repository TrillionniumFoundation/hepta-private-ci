"""Pair the sparse HIA and previous dense HIA on identical frozen probabilities."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from massive_data import checked
from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_native_sparse import Sparse,encode,PIN
from utf8_native_switch import PREFIX,Switch,header,PIN as OLD
from utf8_native_switch_trial import condition
from utf8_switch_control import dataset
from utf8_switch_live import router

PREVIOUS="149c2f6623f716b6034c6a04fa18c2a32d7e8a4c9489dac81b0b62bfdd0844c1"


def trial(dense,sparse,d,edges,table,ref):
    n,mode=len(d["x"]),ref["mode"]
    rows=np.empty((n,23),dtype="<u8")
    rows[:,0]=0
    rows[d["start"],0]=1
    rows[:,1]=d["x"]
    rows[:,2:].view("<f8")[:]=condition(d,d["start"])
    starts=list(map(int,d["start"][::640]))+[n]
    events=rows[:,:2].tolist()
    source=sha256()
    packet=sha256()
    result=sha256()
    calls=Counter()
    samples=[]
    for idx,(i,j) in enumerate(zip(starts[:-1],starts[1:],strict=True)):
        b=header(j-i,mode,edges,table)+rows[i:j].tobytes()
        source.update(b)
        # Full probability arrays are retained only to replay and audit calls.
        values=rows[i:j,2:].view("<f8").tolist()
        before=perf_counter_ns()
        pack,tally=encode(j-i,mode,edges,table,events[i:j],lambda r,c:values[r][c])
        encoding=perf_counter_ns()-before
        calls.update(tally)
        packet.update(pack)
        require(len(pack)==PREFIX+32*(j-i)+8*(tally["h"]+tally["s"]),"traffic")
        times={}
        for name,kernel,src in ([("dense",dense,b),("sparse",sparse,pack)][::1-2*(idx%2)]):
            rc,got,t=kernel.invoke(src,j-i)
            require(rc==0 and len(got)==64*(j-i),"native switch")
            if times:
                require(got==first,"outputs")
            else:
                first=got
            times[name]=t
        result.update(got)
        samples.append(dict(events=j-i,dense_bytes=len(b),sparse_bytes=len(pack),
                            encode_ns=encoding,native_ns=times))
        print(mode,idx,j-i,len(pack),flush=True,file=sys.stderr)
    require(result.hexdigest()==ref["outputs"] and source.hexdigest()==ref["inputs"],"old receipt")
    require(calls["visits"]==ref["visits"] and calls["extra"]==ref["extra"] and
            calls["s"]==n-ref["gate_histogram"][-1],"work")
    return dict(samples=samples,tally=dict(calls),events=n,dense=source.hexdigest(),
                sparse=packet.hexdigest(),outputs=result.hexdigest())


def run(image,old,prior,path,*args):
    frozen=checked(prior,PREVIOUS)
    seq,_=prepare(*args)
    edges,table=router(seq)
    require(frozen["image"]==OLD and digest(edges.tolist())==frozen["edges"] and
            digest(sorted(table.items()))==frozen["votes"],"configuration")
    d=dataset(path)
    dense,sparse=Switch(old),Sparse(image)
    return dict(image=PIN,previous=PREVIOUS,plans={
        name:trial(dense,sparse,d,edges,table,ref) for name,ref in frozen["plans"].items()})


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
