"""Evaluate prices from the frozen pair schedule; retain failed comparisons."""
import os
import json
from pathlib import Path
from hashlib import sha256
import sys
import numpy as np
from .archive import need
from .fit import save
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .pair import core
from .nested import source,roll
from .frontier import trace,region


def run(root,pin):
    raw = (root/"pair_lock.json").read_bytes()
    need(sha256(raw).hexdigest()==pin,"freeze")
    locked = json.loads(raw)
    old = json.loads((root/"stack.json").read_bytes())
    need(locked["train"]==old["train"],"train")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    a,_ = read(root,"train",labels,old["train"])
    z = layout(a,k,False)
    h = history(a["sizes"],a["y"],k)
    msg,_ = packets(z,h,k,range(8))
    w,r,f = core(z,h,a,k,msg)
    need(f==locked["final"],"final")
    b,_ = read(root,"test",labels,old["test"])
    d = source(layout(b,k,False),history(b["sizes"],b["y"],k),b,-1,w)
    scores = dict(freeze=pin,test=old["test"],prices={})
    x,c,meta = trace(d,w,r)
    scores["frontier"] = dict(details=meta,choices=region(c))
    for name,row in locked["prices"].items():
        price = float.fromhex(row["limit"])
        result = roll(d,w,r,price)
        y = result["free"]
        v = [y[j] for j in ("complete","hits","false_call","correct")]
        need(c[np.searchsorted(x,price,side="right")-1].tolist()==v,"threshold")
        result["gate"] = [v[0]>199,v[1]>=1389,v[2]<=426]
        scores["prices"][name] = result
        print(name,price,v,result["gate"])
    print(scores["frontier"])
    save(root,"pair_eval.json",scores)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]),sys.argv[1])
