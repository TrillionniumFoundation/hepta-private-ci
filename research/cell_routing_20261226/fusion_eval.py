"""All nonempty catalog subsets with the same frozen quota and one shared action."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np

from action_edge_eval import frozen
from choice_compare import test_tape
from edge_credit_eval import settings
from fusion import ARMS,FULL,N,members,schedule,simulate
from fusion_stage import load,LOCK
from method_data import sha,NONE
from method_eval import paired
from method_stage import sources
from prefix import HERE,require

CODES = (*LOCK,"fusion.py","fusion_eval.py","action_edge_eval.py","edge_credit.py","edge_credit_fit.json")


def populations(data,gate):
    call = data.label!=NONE
    good0 = ~gate&~call
    groups = int(data.group.max())+1
    count = lambda t:np.bincount(data.group[t],minlength=groups)
    info = np.stack([count(~call),count(call),count(good0)],axis=1)
    return data.group[gate],data.label[gate],count(~gate&call),info


def measure(a,base):
    g,y,missing,counts = base
    n = len(missing)
    correct = a==y
    exact = np.bincount(g[correct],minlength=n)
    failures = np.bincount(g[~correct],minlength=n)+missing
    perfect = failures==0
    t = np.column_stack((counts,exact,perfect.astype(int)))
    return [int(exact.sum()),int(perfect.sum())],t


def study(rows,k):
    out = {}
    for n in range(1,N+1):
        subset = [v[k] for i,v in rows.items() if i.bit_count()==n]
        def bounds(t):
            return [min(t),str(F(sum(t),len(t))),max(t)]
        out[n] = dict(n=len(subset),exact=bounds([a for a,b in subset]),
                      perfect=bounds([b for a,b in subset]))
    delta = []
    for a in rows:
        for i in range(N):
            b = a|(1<<i)
            if b!=a:
                delta.append([r-l for l,r in zip(rows[a][k],rows[b][k],strict=True)])
    require(len(delta)==186,"inclusions")
    def signs(v):
        return dict(wins=sum(t>0 for t in v),ties=v.count(0),losses=sum(t<0 for t in v),
                    worst=min(v),best=max(v))
    return dict(by_size=out,exact=signs([t[0] for t in delta]),perfect=signs([t[1] for t in delta]),
                opposite=sum(a*b<0 for a,b in delta))


def collect(root,tape,folder,reverse):
    base,gate = test_tape(root,tape)
    policy = settings()["results"]["bp"]["selected"]
    cuts = frozen()["threshold"]
    c = schedule(base.group,base.depth,base.catalog,gate)
    views = [load(folder,gate,i) for i in range(N)]
    first = json.loads((HERE/"style_eval.json").read_text())["versions"]
    records,count,hashes,wire,own = {},{},{},{},{}
    panel = populations(base,gate)
    compact = {}
    subset_ids = range(1,FULL+1)
    for subset in reversed(subset_ids) if reverse else subset_ids:
        indices = members(subset)
        scores,use,net = simulate([views[i] for i in indices],c,cuts,policy,subset==FULL)
        if net:
            wire = net
        row = {"reads":int(use.sum())}
        for key,a in scores.items():
            row[key],totals = measure(a,panel)
            if subset in (1,FULL-1,FULL) or len(indices)==N-1:
                count[subset,key] = totals
            if len(indices)==1:
                j = indices[0]
                reference = first[str(j)]["scores"]
                target = reference[dict(closed="closed",always="always_bp",limited="limited_bp",vote="limited_bp")[key]]
                stamp = np.full(len(gate),NONE,np.int32)
                stamp[gate] = a
                good = sha(stamp)==target["actions"]
                own[f"{j}/{key}"] = dict(identical=good,exact=row[key][0]-target["exact"],
                                         perfect=row[key][1]-target["perfect"])
            if subset in (1,FULL-1,FULL):
                compact[str(subset)+"/"+key] = sha(a.astype("<i4"))
        records[subset] = row
        hashes[subset] = sha(np.stack([use,*[scores[k] for k in ARMS]]).astype("<i4"))
    require(all(v["identical"] for v in own.values()),"singletons disagree, inspect ties")
    summary = {k:study(records,k) for k in ARMS}
    comparisons = {}
    for k in ARMS:
        comparisons[k+" all minus original"] = paired(count[FULL,k],count[1,k],52842)
    for k in ("closed","always","vote"):
        comparisons["limited minus "+k] = paired(count[FULL,"limited"],count[FULL,k],52842)
    for j in range(N):
        comparisons[f"limited minus drop{j}"] = paired(count[FULL,"limited"],count[FULL^(1<<j),"limited"],52842)
    return dict(code=sources(CODES),rows=records,summary=summary,wire=wire,comparisons=comparisons,
                singleton=own,subset_digest=hashes,selected=compact,
                populations=dict(calls=int((base.label!=NONE).sum()),gated=int(gate.sum()),groups=len(panel[2]),
                                 skips=int((base.label==NONE).sum()),skip_ok=int(panel[3][:,2].sum())),
                tables=[t.identity() for t in views])


if __name__=="__main__":
    print(json.dumps(collect(*(Path(v) for v in sys.argv[1:4]),bool(int(sys.argv[4]))),
                     sort_keys=True,separators=(",",":")))
