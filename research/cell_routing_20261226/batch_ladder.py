"""Frozen ranking readout on each of the 9,850 requests. No labels or runtime oracle."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as now
import json
import sys
import numpy as np

from batch_read import Batch
from ladder_predict import features,read,train
from massive_data import checked
from massive_panel import body,digest,require

PIN="a5bc93dccaa23df0675cbf6d071a6a7666ba3b52aa989fa139280234cbf272fc"


def run(lib,actions,*args):
    machine=Batch(lib)
    commitment=checked(Path(actions)/"ladder_actions.json",PIN)
    plans=json.loads((Path(actions)/"90.json").read_bytes())
    require(digest(plans)==commitment["masks"]["90"],"plan")
    q,more,labels,panels,groups=read(*map(Path,args))
    x,y=np.vstack([q["x"],more]),np.r_[q["y"],labels]
    wg,org=train(2,x,y,q["p"])
    times=[0,0]
    checksum=[sha256(),sha256()]
    calls=[0,0]
    diff=[0.,0.]
    sizes=[0,0]
    def verify(w,z,version,global_head):
        w=np.ascontiguousarray(w.T,dtype="<f8")
        buf=memoryview(w).tobytes()
        host=z@w.T
        expected=host.argmax(1)
        parts=[]
        t=int(global_head)
        for lo in range(0,len(z),32):
            tick=now()
            raw=machine.predict(w,z[lo:lo+32],version)
            times[t]+=now()-tick
            checksum[t].update(raw)
            calls[t]+=1
            parts.append(raw)
        preds=np.frombuffer(b"".join(parts),dtype="<f8").reshape(host.shape)
        require(np.array_equal(preds.argmax(1),expected) and w.tobytes()==buf,"argmax or weights")
        delta=float(np.max(np.abs(preds-host)))
        require(delta<1.e-10,"matrix error")
        diff[t]=max(diff[t],delta)
        sizes[t]+=len(host)
        return expected
    for j,m in enumerate(q["menu"]):
        inv=np.full(150,-1)
        inv[m]=np.arange(len(m))
        use=inv[y]>=0
        w,org2=train(2,x[use],inv[y[use]],q["p"][m])
        for name,raw,gate in zip(commitment["panels"],panels,groups,strict=True):
            saved=plans[name][j]
            ids,old=gate[j]
            require(ids.tolist()==saved["ids"] and old.tolist()==saved["old"],"requests")
            z=raw[ids]
            predicted=verify(w,features(z,org2),9000+j,False)
            require(predicted.tolist()==[a[2] for a in saved["answers"]],"stored local actions")
            verify(wg,features(z[:1],org),9100,True)
        print(j,sizes,calls,file=sys.stderr,flush=True)
    require(sizes==[9850,30],"panel coverage")
    return dict(actions=PIN,image=machine.image,requests=sizes,calls=calls,
                max_error=diff,native_ns=times,sha256=[h.hexdigest() for h in checksum])


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
