"""Exact finite-panel ceilings for rank-preserving call thresholds."""
from itertools import product
import json
import os
from pathlib import Path
import numpy as np
from .archive import need,split
from .model import design
from .events import frame,identity,prepare
from .score import count
from .fit import save


def margins(data,model,k,limits=None):
    # Without limits, use the reference history to derive constraints.
    # With limits, feed back only the model's own action and phase.
    truth = data["y"]
    sizes = data["sizes"]
    start = np.cumsum(sizes)-sizes
    prev = np.full(len(sizes),k,dtype=np.int32)
    phase = np.zeros(len(sizes),dtype=np.int32)
    out = np.full(len(truth),-1,np.int32)
    hist = np.empty_like(out)
    diff = np.zeros(len(out))
    b,w = model
    for t in range(max(sizes)):
        j = np.flatnonzero(sizes>t)
        ix = start[j]+t
        x = frame(data["x"][ix],np.full(len(j),t),prev[j],k)
        z = design(x,b,len(w)>65)@w
        best = 1+np.argmax(z[:,1:],axis=1)
        row = np.arange(len(j))
        delta = z[row,best].astype(np.float64)-z[:,0].astype(np.float64)
        need(np.isfinite(delta).all(),"score")
        hist[ix],diff[ix] = phase[j],delta
        if limits is None:
            out[ix] = best
            action = truth[ix]
        else:
            action = np.where(delta>np.asarray(limits)[phase[j]],best,0)
            out[ix] = action
        phase[j] |= (action!=0)
        prev[j] = np.where(action<0,k+1,action)
    return out,hist,diff


def box(y,choice,stage,gap):
    # Non-call requires threshold >= gap, call requires threshold < gap.
    if np.any((y!=0)&(choice!=y)):
        return None
    return tuple((gap[(stage==i)&(y==0)].max(initial=-np.inf),
                  gap[(stage==i)&(y!=0)].min(initial=np.inf)) for i in (0,1))


def best(boxes):
    # The only events that can increase coverage are left endpoints.
    good = [b for b in boxes if all(l<h for l,h in b)]
    if not good:
        return 0,(0.,0.)
    a = np.array(good)
    xs = np.unique(a[:,0,0])
    ys = np.unique(a[:,1,0])
    lo,hi = (np.searchsorted(ys,a[:,1,i]) for i in (0,1))
    top = 0
    for x in xs:
        chosen = (a[:,0,0]<=x)&(x<a[:,0,1])
        delta = np.bincount(lo[chosen],minlength=len(ys)+1)-np.bincount(hi[chosen],minlength=len(ys)+1)
        c = np.cumsum(delta)[:-1]
        i = int(c.argmax())
        if c[i]>top:
            top = int(c[i])
            point = float(x),float(ys[i])
    return top,point


def solve(data,model,k,ref):
    choice,phase,gap = margins(data,model,k)
    stops = np.cumsum(data["sizes"])
    yes = []
    for a,b in zip(stops-data["sizes"],stops,strict=True):
        rect = box(data["y"][a:b],choice[a:b],phase[a:b],gap[a:b])
        if rect is not None:
            yes.append(rect)
    both = [((max(a,c),min(b,d)),(-np.inf,np.inf)) for (a,b),(c,d) in yes]
    def evaluate(point,expected=None):
        raw = margins(data,model,k,point)[0]
        rec = count(data,raw,np.ones(len(stops),dtype=bool),k)
        if expected is not None:
            need(rec["complete"]==expected,"optimum must replay")
        return dict(negative_infinity=[not np.isfinite(p) for p in point],
                    limits=[p if np.isfinite(p) else None for p in point],scores=rec)
    baseline = evaluate((0.,0.))
    need(baseline["scores"]==ref,"all frozen counts and action digest")
    one,s = best(both)
    two,t = best(yes)
    valid = lambda rect: all(l<h for l,h in rect)
    per = sum(valid(b) for b in both)
    per_two = sum(valid(b) for b in yes)
    need(one<=two<=per_two<=len(yes) and one<=per<=per_two,"ceiling")
    return dict(episodes=len(stops),nonempty_rank_bound=len(yes),
                individual=per,individual_two_phase=per_two,original=ref["complete"],
                single=evaluate((s[0],s[0]),one),pair=evaluate(t,two))


def run(root):
    train = root/"train"
    labels = json.loads((train/"classes.local").read_bytes())
    data,_,_ = prepare(split("test"),labels)
    old = json.loads((root/"test.json").read_bytes())
    need(old["holdout"]==identity(data["x"],data["y"],data["hashes"],data["sizes"]),"panel")
    need(old["groups"]["primary"]["episodes"]==len(data["sizes"]),"same panel")
    pinned = json.loads((train/"lock.json").read_bytes())
    rows = {}
    with np.load(train/"models.local.npz",allow_pickle=False) as z:
        for kind,seed in product(("joint","plain","skip"),(41,83,127)):
            key = kind+"8_"+str(seed)
            model = z[key+"_0"],z[key+"_1"]
            need(identity(*model)==pinned["trained"][key]["digest"],"model")
            rows[key] = solve(data,model,len(labels),old["groups"]["all"]["models"][key]["free"])
    save(root,"oracle.json",dict(exposed=True,rows=rows))


if __name__=="__main__":
    run(Path(os.environ["ARUN"]))
