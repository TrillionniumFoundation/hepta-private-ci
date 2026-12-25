"""No side effects. Public-service identifiers, descriptors and teacher-forced prefixes."""
from collections import deque
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np
from scipy.sparse import csr_matrix

from prefix import Q,root
from ..dialogue import events
from ..dialogue.fit import solve,JOINT
from ..recursive.fit import require,quant

HERE = Path(__file__).resolve().parent
DEV = "b6cdf2665e8c2968a4dfe3438d3c5c3dea3a99f7"
SCHEMA = dict(train="4d5f81f28d15fbbd3d792dd14afc8e46cefb6e4b",
              dev="17c2be3f31433521f2c3d14ac0db7f0608a79b28")
D = 1024


def split_case(text):
    return re.sub("(?<=[a-z0-9])(?=[A-Z])"," ",text)


def unit(x):
    n = np.linalg.norm(x)
    return x/n if n else x


def encode(text):
    x = np.zeros(D)
    for token in set(events.tokens(text)):
        d = hashlib.sha256(token.encode("ascii")).digest()
        x[int.from_bytes(d[:2],"little")%D] += 1 if d[2]&1 else -1
    return unit(x)


def names(pair):
    return encode(split_case(" ".join(pair)))


def describe(services):
    table = {}
    for s in services:
        for action in s["intents"]:
            key = s["service_name"],action["name"]
            require(key not in table,"ambiguous declared action")
            table[key] = unit(names(key)+encode(s["description"])+encode(action["description"])
                              +encode(split_case(" ".join(action["required_slots"]))))
    require(table,"missing catalogue")
    keys = sorted(table)
    return tuple(keys),np.vstack([table[k] for k in keys])


def schema(repo,split):
    oid = SCHEMA[split]
    raw = events.git(repo,"cat-file","blob",oid)
    require(hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==oid,"schema version")
    return describe(json.loads(raw)),hashlib.sha256(raw).hexdigest()


def decisions(dialogue):
    """No service list, state, slot value or current label reaches the query."""
    views = deque(maxlen=4)
    previous = None
    ready = False
    calls_seen = 0
    for turn in dialogue["turns"]:
        if turn["speaker"]=="USER":
            ready = True
            views.appendleft(encode(turn["utterance"]))
            continue
        require(turn["speaker"]=="SYSTEM","speaker")
        if ready:
            view = unit(sum(v*.7**i for i,v in enumerate(views)))
            query = unit(view+.5*names(previous)) if previous else view
        calls = [(f["service"],f["service_call"]["method"]) for f in turn["frames"]
                 if f.get("service_call") is not None]
        if ready:
            yield view,query,calls_seen==0,calls[0] if calls else None
        if calls:
            previous = calls[0]
            calls_seen += len(calls)
        ready = False


@dataclass(frozen=True)
class Model:
    gate: np.ndarray
    weight: np.ndarray
    original: tuple
    available: tuple
    similarity: np.ndarray
    text: np.ndarray

    def rank(self,x,z):
        fitted = (z@self.weight[:-1]+self.weight[-1])/Q
        direct = np.zeros((len(z),len(self.available)))
        for j,key in enumerate(self.available):
            if key in self.original:
                direct[:,j] = fitted[:,self.original.index(key)]
        projected = fitted@self.similarity
        history = z@self.text.T
        return dict(description=x@self.text.T,history=history,direct=direct,
                    projected=projected,combined=projected+.5*history)


def learn(repo):
    lock = json.loads((HERE.parent/"dialogue/frozen.json").read_bytes())
    (train,des),a = schema(repo,"train")
    (dev,text),b = schema(repo,"dev")
    gh = np.zeros((321,321))
    gr = np.zeros((321,2))
    h = np.zeros((D+1,D+1))
    r = np.zeros((D+1,len(train)))
    counts = np.zeros(len(train),dtype=int)
    seen = set()
    files = {}
    for filename,digest,items in events.data(repo,"train"):
        files[filename] = digest
        inputs,_,keys,contents,_ = events.batches(items)
        seen.update(contents)
        gh += inputs.features.T@inputs.features
        gr += inputs.features.T@inputs.answers
        batch = [(q,train.index(target)) for dialogue in items
                 for _,q,first,target in decisions(dialogue) if target]
        require(len(batch)==int(inputs.answers[:,1].sum()),"training calls")
        if batch:
            query,label = zip(*batch)
            u = csr_matrix(np.c_[np.stack(query),np.ones(len(query))])
            h += (u.T@u).toarray()
            r += u.T@np.eye(len(train))[list(label)]
            counts += np.bincount(label,minlength=len(train))
    require(files==lock["files"],"training inputs")
    gate = solve(gh,gr,JOINT)
    require(root(gate.tolist())==lock["heads"]["joint_127"],"changed binary gate")
    w = quant(np.linalg.solve(h+4*np.eye(D+1),r))
    sim = des@text.T
    model = Model(gate,w,train,dev,sim,text)
    record = dict(ordinal_lock=root(lock),calls=int(counts.sum()),min_support=int(counts.min()),
        max_support=int(counts.max()),covered=int((counts!=0).sum()),catalogues=[len(train),len(dev)],
        common=len(set(train)&set(dev)),schemas=dict(train=a,dev=b),head=root(w.tolist()),
        gate=root(gate.tolist()),features=D,coefficient_count=int(w.size),
        similarity=root(np.rint(sim*Q).astype(int).tolist()),
        definition={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest()
                    for n in ["PLAN.md","model.py","score.py"]})
    return model,seen,record


if __name__=="__main__":
    print(json.dumps(learn(Path(sys.argv[1]))[-1],sort_keys=True,indent=2))
