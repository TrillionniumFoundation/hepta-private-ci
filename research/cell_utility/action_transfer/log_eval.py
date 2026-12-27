"""Replay only the frozen matched models and measure actual free histories."""
import os
import json
import sys
from pathlib import Path
from hashlib import sha256
import numpy as np
from threadpoolctl import threadpool_info
from .archive import need
from .fit import save
from .model import clock
from .lexical import layout
from .lexical_run import read
from .stack import history,packets
from .stack import basis
from .nested import source
from .matched import project,trajectory,rollout
from .events import identity
from .log_projection import EPS
from .price_curves import MATCHED
from .frontier import region


def values(s):
    return [s["free"][i] for i in ("complete","hits","false_call","correct")]


def run(root,pin):
    need(all(t["num_threads"]==1 for t in threadpool_info()),"threads")
    raw = (root/"log_lock.json").read_bytes()
    need(sha256(raw).hexdigest()==pin,"freeze")
    meta = json.loads(raw)
    prior = json.loads((root/"previous_eval.json").read_bytes())
    ref = json.loads((root/"previous_lock.json").read_bytes())
    need(meta["source"]==ref["train"],"same source")
    labels = json.loads((root/"train"/"classes.local").read_bytes())
    k = len(labels)
    a,_ = read(root,"train",labels,meta["source"])
    h = history(a["sizes"],a["y"],k)
    z = layout(a,k,False)
    msg,_ = packets(z,h,k,range(8))
    w = basis(sum(msg.values()),z[1],k)
    rows = {}
    with np.load(root/"log.local.npz",allow_pickle=False) as archive:
        need(meta["previous"]==MATCHED and meta["eps"]==EPS,"scheme")
        for name in [*EPS,"central"]:
            model = (archive[name],)
            expected = meta["final"]["central"] if name=="central" else meta["final"]["models"][name]["weights"]
            need(identity(*model)==expected,"model")
            rows[name] = model
    b,_ = read(root,"test",labels,prior["test"])
    d = project(source(layout(b,k,False),history(b["sizes"],b["y"],k),b,-1,w))
    out = dict(freeze=pin,test=prior["test"],rows={})
    ns = {}
    for name,model in rows.items():
        price = float.fromhex(meta["calibration"][name if name!="central" else "projected"]["limit"])
        item = out["rows"][name] = {}
        ns[name] = {}
        for arm,t in (("base",0.),("selected",price)):
            u,ns[name][arm] = clock(rollout,d,w,model,t)
            item[arm] = u
            scores = values(u)
            u["old_gates"] = [scores[0]>199,scores[1]>=1389,scores[2]<=426]
            print(name,arm,t,scores,flush=True)
            u["stronger"] = [scores[0]>213,scores[1]>=1412,scores[2]<=397]
    out["central_same"] = {}
    for arm in ("base","selected"):
        left,right = (out["rows"][m][arm] for m in ("projected","central"))
        out["central_same"][arm] = all(left[key]==right[key] for key in ("free","given"))
    for name,model in rows.items():
        (x,c,m),ns[name]["sweep"] = clock(trajectory,d,w,model)
        item = out["rows"][name]
        for arm in ("base","selected"):
            q = item[arm]
            need(c[np.searchsorted(x,q["threshold"],side="right")-1].tolist()==values(q),"sweep")
        item["bounds"] = dict(coverage=m,sections=region(c))
    save(root,"log_eval.json",out)
    save(root,"log_eval_ns.json",ns)


if __name__=="__main__":
    run(Path(os.environ["ARUN"]),sys.argv[1])
