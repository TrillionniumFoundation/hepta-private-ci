"""Rolling supervised tree with out-of-window comparisons. Histories only."""
from collections import Counter, deque
import json
from pathlib import Path
import sys

import numpy as np

from moments import quantize, solve
from prefix import root
from .freeze import HERE, matrix
from .score import decide, extract, read_target, readout
from .switch import FILES


def tasks(folder,agent,exclude):
    parts = {}
    for key,digests in FILES.items():
        episodes,_ = read_target(folder,agent,digests,"_telecom-workflow_"+key+"_")
        rows, task, _ = extract(episodes)
        x,y = matrix(rows)
        ids = np.array(task)
        parts[key] = [(x[ids == k],y[ids == k,1]) for k in sorted(set(task)-exclude)]
    return parts


def weights(y):
    counts = np.bincount(y,minlength=2)
    return len(y)/((counts > 0).sum()*counts[y])


def stack(stream,balanced):
    x,y = (np.concatenate(v) for v in zip(*stream,strict=True))
    w = np.concatenate([weights(target) for _,target in stream]) if balanced else np.ones(len(y))
    return x,y,w


def leaf_ids(x,tree):
    out = np.zeros(len(x),int)
    for i,(leaf,bit) in enumerate(tree):
        out[(out==leaf)&(x[:,bit]==1)] = i+1
    return out


def fit(data,tree):
    x,y,w = data
    labels = np.eye(2)[y]
    leaf = leaf_ids(x,tree)
    heads = []
    for j in range(len(tree)+1):
        m = leaf==j
        if not m.any():
            m = np.ones(len(y),bool)
        design = x[m].T*w[m]
        heads.append(quantize(solve(design @ x[m],design @ labels[m])))
    return heads


def predict(x,tree,heads,check=None):
    logits = np.zeros((len(x),2),dtype=np.int64)
    leaf = leaf_ids(x,tree)
    for j,h in enumerate(heads):
        part = x[leaf==j]
        if not len(part):
            continue
        logits[leaf==j] = part @ np.array(h).T
        if check is not None:
            check.setdefault(root(h),(h,[]))[1].append(part)
    return decide(logits)


def proposal(data,tree):
    x,y,w = data
    choices = []
    for l in range(len(tree)+1):
        m = leaf_ids(x,tree)==l
        if m.sum()<32:
            continue
        z = x[m,:64].astype(float)
        n = z.sum(axis=0)
        good = np.flatnonzero((n>=16)&(len(z)-n>=16))
        if len(good):
            a = w[m] @ z[:,good]
            b = w[m].sum()-a
            p = (y[m]*w[m]) @ z[:,good]
            q = (y[m]*w[m]).sum()-p
            gain = (a*b/(a+b))*(p/a-q/b)**2
            for i,g in zip(good,gain,strict=True):
                choices.append((-float(g),l,int(i)))
    return min(choices)[1:] if choices else None


def grow(history,balanced):
    data = stack(history[:12],balanced)
    def val(t):
        heads = fit(data,t)
        return float(np.mean([(predict(x,t,heads)==y).mean() for x,y in history[12:]]))
    tree = ()
    score = val(tree)
    for _ in range(2):
        pair = proposal(data,tree)
        if pair is None:
            break
        alt = tree+(pair,)
        trial = val(alt)
        if trial <= score+.005:
            break
        tree,score = alt,trial
    return tree


def make(history,kind):
    balanced = kind.startswith("balanced")
    if kind == "role":
        tree = ((0,0),)
    elif kind.endswith("tree") and len(history)==16:
        tree = grow(history,balanced)
    else:
        tree = ()
    return tree,fit(stack(history,balanced),tree)


def performance(batches):
    minority,accuracy = [],[]
    confusion = np.zeros((2,3),dtype=int)
    for y,p in batches:
        hit = y==p
        counts = np.bincount(y,minlength=2)
        accuracy.append(hit.mean())
        if counts.min():
            minority.append(hit[counts[y]==counts.min()].mean())
        np.add.at(confusion,(y,np.where(p == -1,2,p)),1)
    return dict(tasks=len(batches),accuracy=float(np.mean(accuracy)),
                minority=float(np.mean(minority)) if minority else None, mixed=len(minority),
                confusion=confusion.tolist())


def replay(parts,kind,check):
    stream = sum(parts,[])
    previous = deque(maxlen=16)
    outputs,records = [],[]
    for t,(x,y) in enumerate(stream):
        if not previous:
            p = np.zeros(len(x),int)
        elif kind == "last":
            p = np.full(len(x),int(previous[-1][1].mean()>.5))
        else:
            if t <= 16 or t%8==0:
                tree,heads = make(list(previous),kind)
                records.append((t,tree,root(heads)))
            p = predict(x,tree,heads,check)
        outputs.append((y,p))
        previous.append((x,y))
    segments = []
    i = 0
    for block in parts:
        segments.append(performance(outputs[i:i+len(block)]))
        i += len(block)
    later = [r[1] for r in records if r[0]>=16]
    return dict(overall=performance(outputs),segments=segments,refreshes=len(records),
                models=root(records),changes=sum(a!=b for a,b in zip(later,later[1:])),
                transitions=[list(p) for p in later],
                leaves=dict(sorted(Counter(len(a)+1 for a in later).items())))


def run(folder,models,binary):
    frozen = json.loads(Path(models).read_bytes())
    if root(frozen)!=json.loads((HERE/"adapt_freeze.json").read_bytes())["payload"]:
        raise ValueError("training exclusion drift")
    out = {}
    for agent in ("o4","gpt"):
        parts = tasks(folder,agent,set(frozen["keys"][:16]))
        op = parts["op"]
        ret = [op[:len(op)//2],parts["no-user"],op[len(op)//2:]]
        check = {}
        out[agent] = {}
        for name,stream in (("regular",list(parts.values())),("return",ret)):
            out[agent][name] = {k:replay(stream,k,check) for k in
                                ("last","single","role","tree","balanced_single","balanced_tree")}
        rows = 0
        for h,batches in check.values():
            z = np.unique(np.concatenate(batches),axis=0)
            readout(binary,[h],z)
            rows += len(z)
        out[agent]["native"] = dict(heads=len(check),distinct_pairs=rows)
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
