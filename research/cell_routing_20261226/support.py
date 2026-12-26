"""Decompose infeasibility without publishing per-prefix or trial assignments."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

from compact import batch, development
from prefix import DOMAINS, HERE, load, require
from split_fit import routed
from split_lock import lock
from whole import compact, cover


def classify(keys, labels, support, mask, branches):
    # Partition failures in order. A key is a 64-bit observation without time
    # or identity beyond the features actually given to the model.
    if len(set(zip(keys,labels,strict=True))) > len(set(keys)):
        return "inconsistent_key"
    if not all(support):
        return "no_reader"
    if cover(mask,branches)[0] is None:
        return "routing"
    return "reachable"


def explain(data,nodes,params,fixed,whole,expected,backward=False):
    pos, labels, hashes = routed(data,nodes,params)
    require(hashes=={int(k):v for k,v in expected.items()},"fixed readers")
    q = len(data.y)
    reach = np.zeros(q,dtype=bool)
    top2 = reach.copy()
    top3 = reach.copy()
    seen = np.zeros(q,dtype=np.int64)
    count = seen.copy()
    bad = seen.copy()
    offered = seen.copy()
    for i in sorted(pos,reverse=backward):
        ix = pos[i]
        logits = data.x[ix].astype(np.int64) @ params[i]
        y = data.y[ix]
        offer = labels[i].astype(np.int64)
        # Stable descending scores, lower action ID first on exact ties.
        correct = logits[np.arange(len(ix)),y][:,None]
        rank = (logits>correct).sum(1)+((logits==correct)&(np.arange(data.actions)<y[:,None])).sum(1)
        require(np.array_equal(rank==0,offer==y),"rank")
        seen[ix] |= 1<<i
        count[ix] += 1
        offered[ix] |= 1<<offer
        reach[ix] |= rank==0
        top2[ix] |= rank<2
        top3[ix] |= rank<3
        bad[ix[offer!=y]] |= 1<<i
    require(np.array_equal(~reach,seen==bad),"every reader")
    same = (offered & (offered-1))==0
    keys = np.packbits(data.x[:,:64],axis=1,bitorder="little").view("<u8").reshape(-1)
    branches = set(fixed["picked"]["full"])
    stats = []
    for j,ref in enumerate(whole["summary"]):
        keep = data.teacher==j
        def score(rows):
            return [int(x[rows].sum()) for x in (np.ones(q,bool),~reach,~reach&same,~top2,~top3)]
        counts = {"all":score(keep),"reply":score(keep & (data.y==0)),
                  "tool":score(keep & (data.y>0)), "first":score(keep & (data.step==0)),
                  "next_3":score(keep & (data.step>0)&(data.step<4)),
                  "later":score(keep & (data.step>=4))}
        depth = {str(k):score(keep&(count==k)) for k in range(1,6)}
        per_action = {str(k):score(keep&(data.y==k)) for k in range(data.actions)}
        classes, hist = Counter(),Counter()
        broken, have2, have3, unavoidable = 0,0,0,0
        for b in data.blocks():
            if not keep[b.start]:
                continue
            m = int(np.bitwise_or.reduce(bad[b]))
            hist[m] += 1
            classes[classify(keys[b],data.y[b],reach[b],m,branches)] += 1
            broken += int(not reach[b].all())
            have2 += int(top2[b].all())
            have3 += int(top3[b].all())
            unavoidable += int((~reach[b]&same[b]).any())
        require(sorted(hist.items())==[tuple(v) for v in ref["items"]],"trial masks")
        require(classes["reachable"]==sum(n for k,n in whole["individual"][j] if k),"covered")
        stats.append(dict(counts=counts,depth=depth,per_action=per_action,
                          trials=dict(classes),no_reader=broken,unanimous_miss=unavoidable,
                          each_top2=have2,each_top3=have3))
    return stats


def main(root,private,dest):
    dest.mkdir(mode=0o700)
    fit = lock(private)
    for d in DOMAINS:
        info = fit[d]
        nodes = {int(k):v for k,v in info["nodes"].items()}
        with np.load(private/"fit0"/(d+".npz"),allow_pickle=False) as source:
            params = {int(k):source[k] for k in source.files}
        data = development(root,d)[2],batch(load(root,d,("score",)),info["columns"])
        expected = json.loads((HERE/f"split_{d}.json").read_bytes())["expected"]
        scores = {}
        for panel,rows in zip(("dev","test"),data,strict=True):
            whole = json.loads((HERE/f"whole_{panel}_{d}.json").read_bytes())
            fixed = info["pruning"]
            check = fixed["readouts"] if panel=="dev" else {k:v["test"][1] for k,v in expected.items()}
            scores[panel] = explain(rows,nodes,params,fixed,whole,check)
        (dest/f"support_{d}.json").write_bytes(compact(scores)+b"\n")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
