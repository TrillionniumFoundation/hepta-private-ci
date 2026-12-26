"""Keep additive statistics while discarding each file's raw examples."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from prefix import root,Q
from hia_online.study_pair import blocks
from ..recursive.agreement import collect,workflow
from ..recursive.nameless import fit,blind
from ..recursive.fit import require,quant
from .events import data,batches,COUNTS,TREE

HERE = Path(__file__).resolve().parent
LEXICAL = np.arange(64,321)
STRUCTURE = np.arange(65)
JOINT = np.arange(321)
PREFIXES = (1,4,16,64,127)


def baseline(archive,folder):
    a,p0,chunks,early,_ = collect(archive,folder)
    _,_,anchor,y = blocks(archive)
    first = np.vstack([x for x,_ in chunks]).astype(np.int64)
    rows = workflow(folder,set(early["o4"][2]))
    valid = rows.keep(rows.valid)
    require(np.array_equal(anchor,a),"wrong old design")
    named,anon = [fit(anchor,y,first,valid,k) for k in (lambda x:x,blind)]
    require(np.array_equal(named.parent,p0),"wrong old head")
    return named,anon,anchor.T@anchor


def solve(gram,rhs,cols,*,parent=None,old=None):
    penalty = 4*np.eye(len(cols))
    target = rhs[cols].copy()
    if parent is not None:
        penalty += old/16
        target += penalty@(parent/Q)
    m = gram[np.ix_(cols,cols)]+penalty
    w = np.linalg.solve(m,target)
    require(abs(m@w-target).max()<1e-6,"solve residual")
    out = np.zeros_like(rhs,dtype=np.int64)
    out[cols] = quant(w)
    return out


def stamp(head):
    return root([a.tolist() for a in [head.parent,head.old,head.first]+
                    [x for w in head.arms for x in [w.anchored,w.null]]])


def learn(repo,named,anon,old):
    h = np.zeros((321,321))
    g = np.zeros((321,2))
    parts = np.zeros((4,321,323))
    files,heads,seen,history = {},{},set(),set()
    total = dict(skipped=0,parallel=0,empty=0,automatic=0)
    steps = {}
    for i,(name,identity,records) in enumerate(data(repo,"train"),1):
        b,extra,ids,contents,info = batches(records)
        require(len(set(ids))==len(ids) and seen.isdisjoint(ids),"duplicate training dialogue")
        seen.update(ids)
        history.update(contents)
        for k,n in info.items():
            total[k] += n
        total["automatic"] += len(extra.group)
        files[name] = identity
        x,y = b.features,b.answers
        h += x.T@x
        g += x.T@y
        for j in range(4):
            take = b.group%4==j
            u = x[take]
            parts[j] += u.T@np.c_[u,y[take]]
        if i in PREFIXES:
            key = f"joint_{i}"
            heads[key] = solve(h,g,JOINT)
            steps[key] = dict(rows=int(h[64,64]),positive=int(g[64,1]),dialogues=len(seen))
    require(len(files)==COUNTS["train"],"incomplete training")
    heads["structure"] = solve(h,g,STRUCTURE)
    heads["words"] = solve(h,g,LEXICAL)
    heads["anchor"] = solve(h,g,STRUCTURE,parent=named.parent,old=old)
    heads["mean"] = np.zeros_like(heads["structure"])
    heads["mean"][64] = quant(g[64]/h[64,64])
    combined = parts.sum(axis=0)
    delta = float(abs(combined-np.c_[h,g]).max())
    require(delta<1e-7 and np.array_equal(solve(combined[:,:321],combined[:,321:],JOINT),
                heads["joint_127"]),"shard disagreement")
    report = dict(heads={k:root(w.tolist()) for k,w in heads.items()},named=stamp(named),
        anonymous=stamp(anon),files=files,identity=root(sorted(seen)),unique_histories=len(history),
        steps=steps,totals=total,split=TREE,shard_max=delta,training_files=len(files),
        definition={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in [HERE/n for n in ("PLAN.md","fit.py","events.py")]})
    return heads,history,seen,report


if __name__=="__main__":
    repo,archive,folder = map(Path,sys.argv[1:])
    print(json.dumps(learn(repo,*baseline(archive,folder))[-1],sort_keys=True,indent=2,allow_nan=False))
