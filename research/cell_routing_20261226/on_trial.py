"""Shadow replay. Current predictions have no path to a real tool or user."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compact import (batch, development, identity, logits, moments, q24, rls_block,
                     solve, system)
from evaluate_compact import locked
from prefix import DOMAINS, HERE, TEACHERS, load, require


class Shadow:
    """One trial at a time. Later prefixes can contain earlier demonstrated actions."""
    def __init__(self,prior):
        self.actions = len(prior)-prior.shape[1]
        self.inv = np.linalg.inv(system(prior)[0])
        self.w = solve(prior)
        self.initial = self.w.copy()
        self.prior = prior.copy()
        self.pending = None
        self.finished = set()
        self.accepted = 0
        self.rows = 0

    def begin(self,key,x):
        require(self.pending is None and key not in self.finished,"order")
        require(x.ndim==2 and x.shape[1]==len(self.w) and 0<len(x)<=65536
                and x.dtype==np.uint8 and (x<=1).all() and (x[:,-1]==1).all(),"features")
        # Linear row-wise function. There is no sequence-level normalization.
        predictions = tuple(logits(x,w).argmax(axis=1) for w in (self.initial,self.w))
        self.pending = key,x.copy()
        return predictions

    def settle(self,key,y,success,granted):
        require(self.pending is not None and self.pending[0]==key, "trial")
        require(type(success) is bool and type(granted) is bool, "grant")
        _,x = self.pending
        if success and granted:
            require(len(x)<=1024 and self.rows+len(x)+self.prior[len(self.w)-1,-1]<=65535,
                    "shadow budget")
            require(y.ndim==1 and len(x)==len(y) and y.dtype.kind in "iu"
                    and (y>=0).all() and (y<self.actions).all(),"targets")
            inv,w = rls_block(self.inv,self.w,x,y)
            q24(w)
            self.inv,self.w = inv,w
            self.rows += len(x)
            self.accepted += 1
        self.finished.add(key)
        self.pending = None


def table(y,models):
    indices = (y==0)
    return [int(indices.sum()),int((~indices).sum()),
            [[int(np.sum((m==y)&indices)),int(np.sum((m==y)&~indices)),int(np.sum((m==0)&~indices))]
             for m in models]]


def grouped(data,pred):
    return [table(data.y[data.group==g],[p[data.group==g] for p in pred])
            for g in np.unique(data.group)]


def stream(root,d,selected,train,prior,deny):
    p = load(root,d,("train",))
    p = p.subset(p.source==2)
    order = np.lexsort((np.arange(len(p.y)),p.trial,p.group,p.source))
    seq = batch(p,selected)
    ok = p.success[order]
    online = Shadow(prior)
    frozen,adapt = np.empty_like(seq.y),np.empty_like(seq.y)
    attempts,successful,refused = 0,0,0
    for sl in seq.blocks():
        i = sl.start
        key = int(seq.group[i]),int(seq.trial[i])
        allowed = not deny or key[0]%3 != 0
        frozen[sl],adapt[sl] = online.begin(key,seq.x[sl])
        require(np.all(ok[sl]==ok[i]),"terminal disagreement")
        # Do not pass targets to the learner on failed or unapproved attempts.
        online.settle(key,seq.y[sl] if ok[i] and allowed else None,bool(ok[i]),allowed)
        attempts += 1
        successful += int(ok[i])
        refused += int(ok[i] and not allowed)
    keep = (train.teacher==2)
    if deny:
        keep &= train.group%3 != 0
    add = train.subset(keep)
    direct = solve(prior + moments(add.x,add.y,add.actions))
    require(online.pending is None and online.rows == len(add.y) and
            online.accepted == successful-refused and np.array_equal(q24(online.w),q24(direct)),
            "incorrect update")
    require(attempts == 4*len(np.unique(seq.group)), "trials with no positions")
    records = dict(attempts=attempts,successful=successful,denied_success=refused,
                   accepted_trials=online.accepted,accepted_rows=online.rows,
                   q24=sha256(q24(online.w).tobytes()).hexdigest())
    for tag,idx in (("all",np.ones(len(ok),bool)),("first",seq.trial==0)):
        records[tag] = grouped(seq.subset(idx),[frozen[idx],adapt[idx]])
    return records


def coalitions(train,held,lock):
    pred = []
    source = []
    for i in range(3):
        b = train.subset(train.teacher==i)
        source.append(moments(b.x,b.y,b.actions))
    for mask in range(8):
        c = sum((m for i,m in enumerate(source) if mask>>i & 1),np.zeros_like(source[0]))
        w = solve(c)
        if mask in (3,7):
            key = "prior" if mask==3 else "direct_1_0"
            require(sha256(w.tobytes()).hexdigest()==lock["digest"][key],"committed comparison")
        pred.append(logits(held.x,w).argmax(axis=1))
    require((pred[0]==0).all(),"empty")
    scores = {}
    for i,name in enumerate(TEACHERS):
        keep = held.teacher==i
        scores[name] = grouped(held.subset(keep),[p[keep] for p in pred])
    return scores


def one(root,d):
    selected,train,_ = development(root,d)
    lock = locked()[d]
    require(identity(d,selected)==lock["manifest"],"representation")
    old = train.subset(train.teacher<2)
    prior = moments(old.x,old.y,old.actions)
    held = batch(load(root,d,("score",)),selected)
    return {"manifest":lock["manifest"],
            "coalitions":coalitions(train,held,lock),
            "full":stream(root,d,selected,train,prior,False),
            "restricted":stream(root,d,selected,train,prior,True)}


if __name__=="__main__":
    result = {d:one(Path(sys.argv[1]),d) for d in DOMAINS}
    result["sources"] = TEACHERS
    result["code"] = sha256((HERE/"on_trial.py").read_bytes()).hexdigest()
    print(json.dumps(result,separators=(",",":"),sort_keys=True))
