"""Fixed, causal feature factorization for a new tool cell. No calls are executed."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
import expand_score as es
from expand_score import e,td,modes,t,require
import roles_input as ri

CODES = ("base","C","O","T","CO","CT","OT","COT")
BUDGETS = (32,128)
RANKS = 14+e.BUCKETS


@dataclass(frozen=True)
class Packet:
    event: e.Event
    history: tuple
    feedback: bytes

    @property
    def step(self):
        return self.event.step


def project(ep,target):
    guesses = iter(e.project(ep,target))
    ready,history,feedback = False,[],bytes(64)
    for m in ep["messages"]:
        if m["role"]=="assistant":
            if ready:
                v = next(guesses)
                yield Packet(v,tuple(history),feedback)
            calls = m.get("tool_calls") or []
            history.append(calls[0]["name"] if calls else e.ORIGINAL[0])
            ready = False
        elif m["role"]=="user":
            ready = not m.get("tool_calls")
        else:
            require(m["role"]=="tool" and m["requestor"] in ("user","assistant"),"event")
            ready = m["requestor"]=="assistant"
            if ready:
                feedback = ri.shape(m.get("content") or "",ri.T)
    require(next(guesses,None) is None,"projected messages")


def read(folder,entry,teacher,subset=None):
    raw = modes.read(folder/entry["name"],entry["size"],entry["sha"])
    out = {}
    for ep in raw["simulations"]:
        k = td.key(ep["task_id"])
        if subset is not None and k not in subset:
            continue
        ticket = k,ep["trial"]
        require(ticket not in out,"repeated trial")
        out[ticket] = list(project(ep,teacher))
    wanted = subset if subset is not None else {td.key(i["id"]) for i in raw["tasks"]}
    require(set(out)=={(k,i) for k in wanted for i in range(4)},"episode scope")
    return out


def repair(known):
    names = sorted(set(known)-set(e.ORIGINAL))
    require(len(names)<=e.BUCKETS,"too many new names")
    answer,used,defer = {},set(),[]
    for n in names:
        k = e.bin_name(n)
        if k in used:
            defer.append(n)
        else:
            answer[n] = k
            used.add(k)
    free = sorted(set(range(e.BUCKETS))-used)
    answer.update(zip(defer,free[:len(defer)],strict=True))
    require(len(set(answer.values()))==len(names),"training collision")
    return answer


def design(rows,remap):
    cache = {k:i for i,k in enumerate(e.ORIGINAL)}
    def label(k):
        if k not in cache:
            cache[k] = len(e.ORIGINAL)+(remap[k] if k in remap else e.bin_name(k))
        return cache[k]
    x = np.zeros((len(rows),193+2*RANKS+64),np.int64)
    for j,p in enumerate(rows):
        x[j,:64] = p.step.x
        x[j,64] = 1
        seq = [label(k) for k in p.history]
        if seq and seq[-1]>=14:
            x[j,65+seq[-1]-14] = 1
        for v in seq:
            if v>=14:
                x[j,129+v-14] = 1
        for off in (0,1):
            if len(seq)>=off+2:
                x[j,193+off*RANKS+seq[-off-2]] = 1
        x[j,-64:] = np.frombuffer(p.feedback,dtype=np.uint8)
    if not remap:
        require(np.array_equal(x[:,:193],e.matrix([p.event for p in rows])),"original features")
    return x


def select(x,code):
    require(code in CODES,"variant")
    parts = [x[:,:193]]
    if "O" in code:
        parts.append(x[:,193:-64])
    if "T" in code:
        parts.append(x[:,-64:])
    return np.column_stack(parts)


def fit(rows,reference):
    actions = [p.event.name for p in rows]
    labels = e.ORIGINAL+tuple(sorted(set(actions)-set(e.ORIGINAL)))
    mapping = repair(actions+[n for p in rows for n in p.history])
    y = np.asarray([labels.index(k) for k in actions])
    before,after = design(rows,{}),design(rows,mapping)
    heads = {}
    for code in CODES:
        active = after if "C" in code else before
        heads[code] = e.coefficients(select(active,code),y,len(labels))
    hashes = {c:sha256(w.astype("<i8").tobytes()).hexdigest() for c,w in heads.items()}
    require(hashes["base"]==reference["weights"]["extended"] and len(rows)==reference["count"] and
            sha256(json.dumps(labels).encode()).hexdigest()==reference["names"],"unaltered evidence")
    record = dict(n=len(rows),labels=len(labels),tracked=len(mapping),
                  repaired=sum(k!=e.bin_name(v) for v,k in mapping.items()),hashes=hashes)
    return (labels,mapping,heads),record


def bind(tele,folder):
    old = json.loads((modes.HERE/"expand_lock.json").read_bytes())
    corpus = td.archive(tele)
    studies = {topic:td.partition(corpus,topic) for topic in td.TOPICS}
    src = modes.sources()
    book,reg = {},{}
    for topic,study in studies.items():
        epochs = {n:read(folder,src["ordinary","no-user",n],n,set(study.blocks[0])) for n in e.TARGETS}
        for target in e.TARGETS:
            for budget in BUDGETS:
                for recipe in e.RECIPES:
                    key = topic,target,budget,recipe
                    seq = e.select(epochs,e.rotation(study),target,budget,recipe)
                    pin = "/".join(map(str,key))
                    book[key],reg[pin] = fit(seq,old[pin])
    return reg,studies,book


if __name__=="__main__":
    print(json.dumps(bind(*map(Path,sys.argv[1:3]))[0],sort_keys=True,separators=(",",":")))
