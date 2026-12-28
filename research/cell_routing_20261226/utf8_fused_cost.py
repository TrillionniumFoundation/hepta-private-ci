"""Pair complete ten-cell fits and predictions, including packing and allocation."""
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter_ns

import numpy as np

from massive_data import checked
from massive_panel import body,require
from utf8_equal import prepare
from utf8_fused import Fused,PIN,frame
from utf8_fused_check import model
from utf8_suffix import JOINED
from utf8_switch_control import dataset
from utf8_switch_live import MAIN,ALT,evaluate,router

TRIAL="15172fce0bfc464c1845ca065cb87666c419eace8e0abfe67c849e2fdd9e0efc"


def run(image,trial,path,*args):
    frozen=checked(trial,TRIAL)
    seq,_=prepare(*args)
    groups=[seq[i] for i in JOINED]
    net=router(seq)
    d=dataset(path)
    kernel=Fused(image)
    text=bytes(d["x"].astype(np.uint8))
    words=[text[i:j+1].decode("utf8") for i,j in zip(d["start"],d["end"],strict=True)]
    results=[]
    for mode,cfg in enumerate([MAIN,ALT]):
        elapsed=[]
        error=0.
        payload=sha256()
        raw=sha256()
        for pos in range(0,len(words),640):
            batch=words[pos:pos+640]
            n=int(d["n"][pos:pos+640].sum())
            clock={}
            for kind in ("hia","python")[::1-2*((pos//640+mode)%2)]:
                start=perf_counter_ns()
                if kind=="hia":
                    data=frame(groups,batch,*net,mode)
                    rc,got,core=kernel.invoke(data,n)
                    require(rc==0,"return code")
                    rows=np.frombuffer(got,dtype="<u8").reshape(n,8)
                    score=-np.log2(rows[:,0].view("<f8"))
                    cuts=np.cumsum([0,*[len(w.encode()) for w in batch[:-1]]])
                    calculated=np.add.reduceat(score,cuts)
                    visited=np.add.reduceat(rows[:,7],cuts)
                else:
                    peers=model(groups)
                    pred=[evaluate(peers,w,net,cfg) for w in batch]
                    actual=np.array([r.switched for r in pred])
                    tally=np.array([r.visits for r in pred])
                clock[kind]=perf_counter_ns()-start
                if kind=="python":
                    del peers
            payload.update(data)
            raw.update(got)
            delta=float(np.max(np.abs(calculated-actual)))
            require(delta<1e-8 and np.array_equal(visited,tally),"host")
            elapsed.append(dict(events=n,wall=clock,kernel=core))
            error=max(error,delta)
            print(mode,pos,n,clock,delta,file=sys.stderr,flush=True)
        ref=frozen["runs"][mode]
        require(ref["native_inputs"]==payload.hexdigest() and ref["outputs"]==raw.hexdigest(),"rerun")
        results.append(dict(mode=mode,maximum_request_error=error,samples=elapsed))
    return dict(image=PIN,trial=TRIAL,runs=results)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*map(Path,sys.argv[1:])))+b"\n")
