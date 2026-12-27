"""Compute all three qualification metrics beyond the first error."""
from .frontier import region,trace
from .model import clock
from .events import identity
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .lexical import layout
from .lexical_run import read
from .stack import history,packets,cross,readout,stamp
from .nested import PENALTY,source,given,threshold,roll


def run(root,pin):
    need(all(v["num_threads"]==1 for v in threadpool_info()),"threads")
    data = (root/"nested_lock.json").read_bytes()
    need(sha256(data).hexdigest()==pin,"freeze")
    lock = json.loads(data)
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    old = json.loads((root/"stack.json").read_bytes())
    need(lock["train"]==old["train"] and lock["folds"][0]["models"]["8"]==old["checks"]["rebuilt"],"previous")
    a,_ = read(root,"train",labels,old["train"])
    k = len(labels)
    z = layout(a,k,False)
    h = history(a["sizes"],z[2],k)
    msg,_ = packets(z,h,k,range(8))
    eq,_,w = cross(z,h,k,msg,"main")
    b,_ = read(root,"test",labels,old["test"])
    d = source(layout(b,k,False),history(b["sizes"],b["y"],k),b,-1,w)
    prior = json.loads((root/"nested_eval.json").read_bytes())
    need(prior["freeze"]==pin,"previous prices")
    result = dict(input=pin,rows={})
    times = {}
    for q in PENALTY:
        r = readout(list(eq.values()),q)
        (x,c,meta),times[q] = clock(trace,d,w,r)
        idx = region(c)
        top = idx["top"]
        oldrow = prior["rows"][str(q)]
        need(c[top,0]==oldrow["oracle"]["free"]["complete"],"old optimum")
        ans = dict(meta=meta,section=idx,identity=identity(x,c),witness={})
        def witness(label,t,i,ref=None):
            rec = roll(d,w,r,t)
            metrics = [rec["free"][a] for a in ("complete","hits","false_call","correct")]
            need(c[i].tolist()==metrics,"interval")
            if ref is not None:
                need(rec["free"]==ref["free"] and rec["given"]==ref["given"],"prior actions")
            ans["witness"][label] = [i,t.hex(),metrics,rec["free"]["prediction"]]
        for label,ref in oldrow.items():
            t = ref["threshold"]
            witness(label,t,int(np.searchsorted(x,t,side="right")-1),ref)
        for label,i in idx.items():
            if label=="passes" or i is None:
                continue
            t = float(x[i]) if i else float(np.nextafter(x[1],-np.inf) if len(x)>1 else 0.)
            witness(label,t,i)
        print(q,meta,idx,[(k,v[2]) for k,v in ans["witness"].items()],flush=True)
        result["rows"][q] = ans
    save(root,"frontier.json",result)
    save(root,"frontier_ns.json",times)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]),sys.argv[1])
