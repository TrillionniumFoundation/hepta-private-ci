"""Single-pass accounting of two separate objectives with one shared prefix."""
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.sparse import csr_matrix,hstack
from prefix import Q,root
from ..context.inputs import batch,matrix,normalized,signed
from ..model import schema,decisions,require,quant,events

HERE = Path(__file__).resolve().parent
D = 4929
GATE = np.r_[0:3648,D-1]
COLUMNS = dict(original=np.r_[3648:4672,D-1],recent=GATE,
               transition=np.r_[0:2624,3648:D])


def history(item):
    previous = None
    ready = False
    for t in item["turns"]:
        if t["speaker"]=="USER":
            ready = True
            continue
        if ready:
            yield previous
        calls = [(f["service"],f["service_call"]["method"]) for f in t["frames"]
                 if f.get("service_call") is not None]
        if calls:
            previous = calls[0]
        ready = False


def prior(pairs):
    out = np.zeros((len(pairs),256))
    for i,a in enumerate(pairs):
        if a is not None:
            family = re.sub(r"_[0-9]+$","",a[0])
            words = {"s "+family,"m "+a[1],"p "+family+" "+a[1]}
            for j,v in normalized(words,256,0):
                out[i,j] = v
    return out


def views(items):
    v,y,groups,ids = batch(items)
    prev = [p for item in items for p in history(item)]
    _,z,first,target = zip(*(a for item in items for a in decisions(item)))
    require([a is None for a in prev]==list(first) and
            np.array_equal(y,[p is not None for p in target]),"unaligned actions")
    x = matrix(v)
    full = hstack((x[:,:-1],csr_matrix(np.stack(z)),csr_matrix(prior(prev)),x[:,-1]),format="csr")
    require(full.shape==(len(y),D),"features")
    return x,full,y,target,prev,groups,ids


def solve(h,b,cols):
    a = h[np.ix_(cols,cols)]
    a.flat[::len(a)+1] += 4.
    w = np.linalg.solve(a,b[cols])
    residual = float(np.linalg.norm(a@w-b[cols]))
    require(residual<1e-7,"residual")
    q = quant(w)
    return q,dict(features=len(cols)-1,parameters=int(w.size),
                  residual=residual,weights=root(q.tolist()))


def fit(repo):
    lock = json.loads((HERE.parent/"frozen.json").read_bytes())
    binary = json.loads((HERE.parent/"context/frozen.json").read_bytes())
    original = json.loads((HERE.parents[1]/"dialogue/frozen.json").read_bytes())
    (train,desc),t = schema(repo,"train")
    (dev,text),d = schema(repo,"dev")
    require(lock["schemas"]==dict(train=t,dev=d),"catalogue")
    matrices = dict(C=desc@text.T,
        M=np.array([[float(a[1]==b[1]) for b in dev] for a in train]))
    matrices["CM"] = (matrices["C"]+matrices["M"])*.5
    gh,gb = np.zeros((3649,3649)),np.zeros((3649,2))
    h,b = np.zeros((D,D)),np.zeros((D,len(train)))
    files = {}
    for filename,sha,items in events.data(repo,"train"):
        x,full,y,target,_,_,_ = views(items)
        gh += (x.T@x).toarray()
        gb += x.T@np.eye(2)[y]
        calls = full[y.astype(bool)]
        if calls.shape[0]:
            labels = [train.index(z) for z in target if z is not None]
            h += (calls.T@calls).toarray()
            b += calls.T@np.eye(len(train))[labels]
        files[filename] = sha
    signed.cache_clear()
    require(files==original["files"] and gh[-1,-1]==164982 and
            h[-1,-1]==gb[-1,1]==50623,"train roster")
    gate,report = solve(gh,gb,np.arange(3649))
    require(report["weights"]==binary["heads"]["cross"]["weights"],"timing gate")
    del gh,gb
    heads,meta = {},{}
    for kind,ix in COLUMNS.items():
        heads[kind],meta[kind] = solve(h,b,ix)
    require(meta["original"]["weights"]==lock["head"],"original action score")
    record = dict(catalogue=root(lock),binary=root(binary),heads=meta,gate=report,
        transfer={k:root(quant(m).tolist()) for k,m in matrices.items()},
        definition={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                    for name in ("fit.py","PLAN.md")})
    return record,(train,dev,matrices,gate,heads)


if __name__=="__main__":
    print(json.dumps(fit(Path(sys.argv[1]))[0],indent=2,sort_keys=True,allow_nan=False))
