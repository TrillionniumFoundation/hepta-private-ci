"""Evaluate training-selected prices first, then show the exposed-panel regret."""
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
    raw = json.loads((root/"test.json").read_bytes())["groups"]["all"]["models"]
    bp = [u["free"] for name,u in raw.items() if name.startswith(("plain8_","skip8_"))]
    need(len(bp)==6,"BP")
    result = dict(freeze=pin,holdout=old["test"],primary=8,rows={})
    def record(r,limit,n=None):
        out = roll(d,w,r,limit,n)
        a = out["free"]
        out["gates"] = [all(a["complete"]>u["complete"] for u in bp),
                        all(a["hits"]>=u["hits"] for u in bp),
                        all(a["false_call"]<=u["false_call"] for u in bp)]
        return out
    for q in PENALTY:
        name = "main" if q==8 else "ridge"+str(q)
        before = old["scores"][name]
        r = readout(list(eq.values()),q)
        need(stamp(w,r)==before["model"],"full fit")
        base = record(r,0.)
        need(base["free"]==before["free"] and base["given"]==before["given"],"frozen predictions")
        t = float.fromhex(lock["controls"][str(q)]["limit"])
        output = dict(base=base,selected=record(r,t))
        if q==8:
            output["shortcut_price"] = record(r,float.fromhex(lock["controls"]["shortcut"]["limit"]))
        result["rows"][q] = output
    for q in PENALTY:
        r = readout(list(eq.values()),q)
        c,g = given(d,w,r)
        best,num = threshold(d["y"],c,g,d["sizes"])
        result["rows"][q]["oracle"] = record(r,best,num)
        for arm,v in result["rows"][q].items():
            print(q,arm,v["threshold"],*[v["free"][s] for s in ("complete","hits","false_call","correct")])
    save(root,"nested_eval.json",result)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]),sys.argv[1])
