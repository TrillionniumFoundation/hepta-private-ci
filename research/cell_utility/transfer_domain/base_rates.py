"""Post-disclosure controls. No access to the protocol label in the gate."""
import json
import sys
from pathlib import Path

import numpy as np

from prefix import root
from .freeze import HERE, matrix
from .score import decide, extract, read_target, readout
from .switch import FILES, ORDER, summary, update


def summarize(episodes,fit,binary):
    rows, tasks, _ = extract(episodes)
    x,y = matrix(rows)
    keep = ~np.isin(tasks,fit["keys"][:16])
    z,i = np.unique(x[keep],axis=0,return_inverse=True)
    _,g = np.unique(np.asarray(tasks)[keep],return_inverse=True)
    role,label = x[keep,0],y[keep,1]
    preds = [decide(readout(binary,fit["models"]["16"][k],z))[i] for k in ORDER]
    preds += [np.zeros(len(i)), np.ones(len(i)),role,1-role]
    # task × correct counts per class and arm. Last two arms implement mixed role actions.
    correct = np.stack([[np.bincount(g,weights=(p==label)&(label==b))
                         for p in preds] for b in range(2)],axis=1).transpose(2,1,0)
    observed = np.array([[np.bincount(g,weights=(label==b)&(role==r))
                         for b in range(2)] for r in range(2)]).transpose(2,0,1)
    return correct,observed


def select(scores,counts):
    m,t,k = scores.shape
    for name,arms in [("six",6),("constant_pair",2),("eight",8)]:
        start = 6 if arms == 2 else 0
        w = np.zeros_like(scores)
        p = np.full((m,arms),1/arms)
        for j in range(t):
            w[:,j,start:start+arms] = p
            p = update(p,1-scores[:,j,start:start+arms])
        yield name,w
    eye = np.eye(k)
    for h in (1,8):
        choices = np.full((m,t),6)
        for j in range(1,t):
            choices[:,j] += (scores[:,max(0,j-h):j,7].mean(axis=1)>.5)
        yield f"last_{h}",eye[choices]
    r = np.full((m,2),.5)
    choices = np.empty((m,t),int)
    for j in range(t):
        choices[:,j] = np.where(r[:,0]>.5,np.where(r[:,1]>.5,7,9),np.where(r[:,1]>.5,8,6))
        c = counts[:,j]
        total = c.sum(axis=2)
        obs = np.divide(c[:,:,1],total,out=r.copy(),where=total!=0)
        r = (r+obs)*.5
    yield "smooth_role",eye[choices]


def diagnostic(correct,observed):
    t = len(correct)
    rng = np.random.default_rng(24122604)
    perm = np.array([np.arange(t)]+[rng.permutation(t) for _ in range(256)])
    ct,truth = correct[perm],observed[perm]
    totals = truth.sum(axis=2)
    scores = ct.sum(axis=2)/totals.sum(axis=2,keepdims=True)
    minor = totals == totals.min(axis=2,keepdims=True)
    denom = (totals*minor).sum(axis=2)
    out = dict(mixed_tasks=int((denom[0]>0).sum()),methods={})
    for name,w in select(scores,truth):
        hit = (ct*w[:,:,None,:]).sum(axis=3)
        accuracy = (scores*w).sum(axis=2).mean(axis=1)
        balanced = (hit.sum(axis=1)/totals.sum(axis=1)).mean(axis=1)
        small = np.divide((hit*minor).sum(axis=2),denom,
                          out=np.full(denom.shape,np.nan),where=denom>0)
        out["methods"][name] = {k:dict(primary=float(v[0]),permutations=summary(v[1:]))
            for k,v in [("task",accuracy),("balanced",balanced),("minority",np.nanmean(small,axis=1))]}
    return out


def run(folder, model, binary):
    fit = json.loads(Path(model).read_bytes())
    if root(fit)!=json.loads((HERE/"adapt_freeze.json").read_bytes())["payload"]:
        raise ValueError("policy drift")
    out = {}
    for a in ("o4","gpt"):
        panels = []
        for v, pins in FILES.items():
            episodes,_ = read_target(folder,a,pins,"_telecom-workflow_"+v+"_")
            panels.append(summarize(episodes,fit,binary))
        out[a] = diagnostic(*(np.concatenate(p) for p in zip(*panels,strict=True)))
        before = json.loads((HERE/"switch.json").read_bytes())[a]["primary"]["expected"]
        if abs(before-out[a]["methods"]["six"]["task"]["primary"])>1e-12:
            raise ValueError("baseline mismatch")
    return out


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
