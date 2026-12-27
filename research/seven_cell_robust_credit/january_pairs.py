"""Exact equal-pair search after the January outcomes were revealed. No new data."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

from january_envelope import rebuild,CONTROLS
from margin_review import OPTIONS
from mix_margin_cpu import HERE,digest
from scale_audit import check


def scan(data,controls):
    n = data.shape[0]
    table = data.sum(1)
    scores = controls.sum(1)
    floor = 2*scores.max(axis=0)+np.array([1,0],np.int64)
    residual = floor-table.max(0)
    chosen = np.flatnonzero((table>=residual).all(1))
    counts = Counter()
    winner = None
    first = None
    independent = np.zeros(len(controls),np.int64)
    records = np.zeros((n,2),"<i4")
    records[:,1] = n
    for slot,i in enumerate(chosen):
        ids = chosen[slot:]
        passed = np.flatnonzero(((table[ids]+table[i])>=floor).all(1))
        if not len(passed):
            continue
        indices = ids[passed]
        totals = data[i,:,0]+data[indices,:,0]
        cells = (totals[:,None,:]>2*controls[None,:,:,0]).sum(2)
        independent += (cells>=9).sum(0)
        worst = cells.min(1)
        labels,qty = np.unique(worst,return_counts=True)
        counts.update({int(k):int(v) for k,v in zip(labels,qty,strict=True)})
        any_ok = np.flatnonzero(worst>=9)
        if len(any_ok):
            j = int(indices[any_ok[0]])
            records[i] = len(any_ok),j
            if first is None:
                first = [int(i),j]
        pos = int(np.argmax(worst))
        key = int(worst[pos]),-int(i),-int(indices[pos])
        if winner is None or key>winner:
            winner = key
    def witness(pair):
        if not pair:
            return None
        i,j = pair
        gain = data[i]+data[j]
        return dict(indices=pair,weights=[OPTIONS[i],OPTIONS[j]],twice=gain.sum(0).tolist(),
                    wins=(gain[:,0]>2*controls[:,:,0]).sum(1).tolist())
    return dict(pairs=n*(n+1)//2,aggregate_floor=floor.tolist(),necessary_per_arm=residual.tolist(),
                retained=int(len(chosen)),aggregate_pass=sum(counts.values()),hist=dict(counts),
                individual_wins=independent.tolist(),all_pass=int(records[:,0].sum()),
                rows=digest(records.tobytes()),first=witness(first),
                strongest=witness([-winner[1],-winner[2]]) if winner else None)


def check_small():
    rng = np.random.default_rng(261227)
    cases = 0
    for n in (1,3,9,33,127):
        x = rng.integers(-7,19,(n,13,2),dtype=np.int64)
        y = rng.integers(-6,10,(4,13,2),dtype=np.int64)
        cnt = agg = 0
        got = scan(x,y)
        for i in range(n):
            for j in range(i,n):
                d = x[i]+x[j]-2*y
                net = d.sum(1)
                keep = bool((net[:,0]>0).all() and (net[:,1]>=0).all())
                agg += int(keep)
                cnt += int(keep and ((d[:,:,0]>0).sum(1)>=9).all())
                cases += 1
        check(got["all_pass"]==cnt and got["aggregate_pass"]==agg)
    return cases


def run(path,api):
    x,y = rebuild(path,api)
    old = json.loads((HERE/"january_envelope.json").read_bytes())
    check(digest(x.astype("<i8").tobytes())==old["digest"])
    return dict(controls=CONTROLS,synthetic=check_small(),registered=False,observations=0,result=scan(x,y))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
