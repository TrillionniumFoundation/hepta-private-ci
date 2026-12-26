"""Grow a tool alphabet on complete public demonstration episodes, never execution arguments."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np
import source_tele as st
from source_tele import td,modes,t,require

BUDGETS = (2,8,32,128)
RECIPES = ("own","other","even","odd")
ORIGINAL = td.ACTIONS
TARGETS = modes.TARGETS
BUCKETS = 64


def bin_name(name):
    if name is None or name in ORIGINAL:
        return None
    return sha256(("tool-bin-1/"+name).encode()).digest()[0]%BUCKETS


@dataclass(frozen=True)
class Event:
    step: object
    novel_last: object
    novel_seen: int
    name: str


def project(ep,teacher):
    # Recover public tool names only for scoring or after completion as supervision.
    steps = iter(td.project(ep,teacher))
    previous,last,mask = None,None,0
    for i,message in enumerate(ep["messages"]):
        if message["role"]=="assistant":
            calls = message.get("tool_calls") or []
            name = calls[0]["name"] if calls else ORIGINAL[0]
            if previous is not None:
                step = next(steps)
                code = ORIGINAL.index(name) if name in ORIGINAL else len(ORIGINAL)
                require(step.y==code and step.sample==t.prefix.root([step.source,teacher,ep["trial"],i])
                        and bool(step.x[38])==bool(mask),"prefix identity")
                yield Event(step,last,mask,name)
            last = bin_name(name)
            if last is not None:
                mask |= 1<<last
            previous = None
        elif message["role"]=="user":
            previous = None if message.get("tool_calls") else "user"
        else:
            require(message["role"]=="tool","role")
            previous = "tool" if message["requestor"]=="assistant" else None
    require(next(steps,None) is None,"all events")


def read_episodes(folder,entry,teacher,subset=None):
    raw = modes.read(folder/entry["name"],entry["size"],entry["sha"])
    out = {}
    for ep in raw["simulations"]:
        task = td.key(ep["task_id"])
        if subset is not None and task not in subset:
            continue
        token = task,ep["trial"]
        require(token not in out and type(token[1]) is int and 0<=token[1]<4,"episode")
        out[token] = list(project(ep,teacher))
    expect = subset if subset is not None else {td.key(k["id"]) for k in raw["tasks"]}
    require(set(out)=={(k,j) for k in expect for j in range(4)},"inventory")
    return out


def matrix(events):
    x = np.zeros((len(events),193),np.int64)
    for i,ev in enumerate(events):
        x[i,:64] = ev.step.x
        x[i,64] = 1
        if ev.novel_last is not None:
            x[i,65+ev.novel_last] = 1
        v = ev.novel_seen
        while v:
            j = (v&-v).bit_length()-1
            x[i,129+j] = 1
            v &= v-1
    return x


def rotation(study):
    # Interleave trial numbers across a fixed ordering of task keys.
    return [(k,j) for j in range(4) for k in sorted(study.blocks[0])]


def select(epochs,order,target,budget,recipe):
    require(target in TARGETS and recipe in RECIPES and budget in BUDGETS and len(order)>=budget,"plan")
    alt, = set(TARGETS)-{target}
    decisions = {"own":(target,target),"other":(alt,alt),"even":(target,alt),"odd":(alt,target)}[recipe]
    rows = []
    for i,key in enumerate(order[:budget]):
        rows.extend(epochs[decisions[i%2]][key])
    require(rows and len({r.step.sample for r in rows})==len(rows),"demonstrations")
    return rows


def coefficients(x,y,k):
    gram = x.T@x
    rhs = x.T@np.eye(k,dtype=np.int64)[y]
    w = np.rint(t.moments.solve(gram,rhs)*t.prefix.Q).astype(np.int64)
    require(np.abs(w).max()<=8*t.prefix.Q and np.abs(x).max()<=1,"range")
    return w


def train(events):
    extra = sorted({v.name for v in events}-set(ORIGINAL))
    names = ORIGINAL+tuple(extra)
    codes = {n:i for i,n in enumerate(names)}
    x = matrix(events)
    y = np.array([codes[r.name] for r in events],np.int64)
    pop = np.bincount(y,minlength=len(names))
    # A fixed permutation preserves counts and changes the alignment only.
    order = sorted(range(len(events)),key=lambda i:sha256(("null-1/"+events[i].step.sample).encode()).digest())
    table = dict(extended=coefficients(x,y,len(names)),plain=coefficients(x[:,:65],y,len(names)),
                 permuted=coefficients(x,y[order],len(names)))
    record = dict(count=len(events),vocabulary=len(names),per_teacher=[sum(e.step.teacher==n for e in events)
                   for n in TARGETS],new=len(extra),bins=len({bin_name(n) for n in extra}),
                  outside=int(pop[len(ORIGINAL):].sum()),frequent=int(pop.argmax()),
                  names=sha256(json.dumps(names).encode()).hexdigest(),
                  weights={k:sha256(v.astype("<i8").tobytes()).hexdigest() for k,v in table.items()})
    return (names,table,int(pop.argmax())),record


def bind(tele,folder):
    lock,raw,banks = st.bind(tele)
    require(lock==json.loads((modes.HERE/"source_tele_lock.json").read_bytes()),"legacy readers")
    index = modes.sources()
    ids = {topic:td.partition(raw,topic) for topic in td.TOPICS}
    bundle,metadata = {},{}
    for topic,study in ids.items():
        train_keys = set(study.blocks[0])
        epochs = {name:read_episodes(folder,index["ordinary","no-user",name],name,train_keys)
                  for name in TARGETS}
        order = rotation(study)
        for name in TARGETS:
            for budget in BUDGETS:
                for recipe in RECIPES:
                    key = topic,name,budget,recipe
                    events = select(epochs,order,name,budget,recipe)
                    model,info = train(events)
                    bundle[key] = model
                    metadata["/".join(map(str,key))] = info
    return metadata,bundle,ids,banks


if __name__=="__main__":
    print(json.dumps(bind(*map(Path,sys.argv[1:3]))[0],sort_keys=True,separators=(",",":")))
