"""Frozen ranking readout on each of the 9,850 requests. No labels or runtime oracle."""
from pathlib import Path
import json
import sys
import numpy as np

from q24_read import Decide
from q24_bench import Audit
from ladder_predict import features,read,train
from massive_data import checked
from massive_panel import body,digest,require

PIN="a5bc93dccaa23df0675cbf6d071a6a7666ba3b52aa989fa139280234cbf272fc"


def run(q_lib,full_lib,actions,*args):
    machine=Decide(q_lib,full_lib)
    commitment=checked(Path(actions)/"ladder_actions.json",PIN)
    plans=json.loads((Path(actions)/"90.json").read_bytes())
    require(digest(plans)==commitment["masks"]["90"],"plan")
    q,more,labels,panels,groups=read(*map(Path,args))
    x,y=np.vstack([q["x"],more]),np.r_[q["y"],labels]
    wg,org=train(2,x,y,q["p"])
    audits=[Audit(), Audit()]
    def verify(w,z,version,global_head):
        w=np.ascontiguousarray(w.T,dtype="<f8")
        buf=memoryview(w).tobytes()
        action=audits[int(global_head)].validate(machine,w,z,version)
        require(w.tobytes()==buf and np.array_equal(action,(z@w.T).argmax(1)),"argmax or weights")
        return action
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
        print(j,audits[0].rows, file=sys.stderr, flush=True)
    require([t.rows for t in audits]==[9850,30],"panel coverage")
    return dict(actions=PIN,full=machine.full.image,quant=machine.quantized.image,
                local=audits[0].report(),global_results=audits[1].report())


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(*sys.argv[1:]))+b"\n")
