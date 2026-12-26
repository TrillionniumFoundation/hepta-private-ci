"""Exact finite deletion breakdown for a fixed panel of candidate submodels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from host_control import assemble
from host_eval import links,predict
from host_pack import get,bytes_for
from host_peer import SCALE,stats,valid
from prefix import HERE


def better(x,y):
    return (x.bit_count(),x)<(y.bit_count(),y)


def withstand(cost,chosen,bucket,cap):
    # Each available row of cost represents one complete conversation.
    total = [sum(row[j] for row in cost) for j in range(15)]
    k = chosen-1
    tests = {}
    witness = {}
    for candidate in range(1,16):
        if candidate==chosen or candidate.bit_count()>cap+1 or not candidate&(1<<bucket):
            continue
        j = candidate-1
        required = total[j]-total[k]+int(not better(candidate,chosen))
        valid(required>=1)
        gains = [(row[j]-row[k],u) for u,row in enumerate(cost) if row[j]>row[k]]
        gains.sort(reverse=True)
        taken = []
        covered = 0
        for value,u in gains:
            taken.append(u)
            covered += value
            if covered>=required:
                witness[candidate] = taken
                break
        tests[str(candidate)] = dict(need=str(required),possible=str(sum(v for v,_ in gains)),
                                     remove=len(taken) if covered>=required else None)
    if not witness:
        return dict(minimum=None,by_candidate=tests)
    rival = min(witness,key=lambda m:(len(witness[m]),m))
    dropped = witness[rival]
    rem = total.copy()
    for idx in dropped:
        rem = [a-b for a,b in zip(rem,cost[idx],strict=True)]
    rows = [[0]*15 for _ in range(4)]
    rows[bucket] = rem
    new = links(rows,cap)[bucket]
    valid(new!=chosen)
    return dict(minimum=len(dropped),rival=rival,after=new,by_candidate=tests)


def restore(tr,expected):
    # Independent reconstruction without hosting, trust no transmitted models.
    messages = [stats(bytes_for(tr,i),i) for i in range(4)]
    g = np.zeros((4,2,65,65),np.int64)
    b = np.zeros((4,2,65),np.int64)
    for i in range(4):
        keep = (tr.held==0)&(tr.source%4==i)
        x = tr.x[keep].astype(float)
        g[i,0] = x.T@x
        b[i,0] = x.T@tr.y[keep]
    weights,msg = assemble(messages,g,b)
    valid(sha256(msg).hexdigest()==expected["candidates"])
    return weights


def episodes(tr,w,expected):
    take = tr.held==1
    group,ids = np.unique(tr.group[take],return_inverse=True)
    ids = ids.ravel()
    route,scores = predict(tr.x[take],w)
    diff = scores-tr.y[take,None].astype(np.int64)*SCALE
    valid(np.abs(diff).max()<2**31)
    # Python integers for aggregation, convert only after verifying all totals.
    data = np.zeros((len(group),4,15),dtype=object)
    np.add.at(data,(ids,route),diff.astype(object)**2)
    totals = data.sum(0)
    valid([[str(x) for x in r] for r in totals]==expected["aggregate_loss"])
    valid(max(totals.ravel())<2**63)
    counts = np.zeros((len(group),4),np.int64)
    np.add.at(counts,(ids,route),1)
    return data.astype(np.int64),counts


def resample(data,seed):
    # Integer dot products in two exact binary64 limbs. No float comparisons of costs.
    n = len(data)
    lo = data.reshape(n,-1)%(1<<32)
    hi = data.reshape(n,-1)//(1<<32)
    bound = n*int(max(lo.max(),hi.max()))
    valid(bound<2**53)
    limbs = np.column_stack([lo,hi]).astype(float)
    rng = np.random.default_rng(seed)
    freq = Counter()
    for z in range(20):
        draws = rng.integers(n,size=(100,n))
        counts = np.stack([np.bincount(r,minlength=n) for r in draws])
        probe = counts.astype(float)@limbs
        a,b = np.hsplit(probe.astype(np.int64).astype(object),2)
        costs = (a+(1<<32)*b).reshape(100,4,15)
        valid(np.array_equal(costs[0],data[draws[0]].astype(object).sum(0)))
        for loss in costs:
            freq[tuple(links(loss.tolist(),2))] += 1
    return freq,bound


def main(root):
    expected = json.loads((HERE/"host_results.json").read_text())["fit"]
    tr = get(root,"train")
    w = restore(tr,expected)
    data,counts = episodes(tr,w,expected)
    n = len(data)
    loss = data.sum(0)
    chosen = links(loss.tolist(),2)
    valid(chosen==expected["masks"]["two"])
    deleted = np.array([links((loss-row).tolist(),2) for row in data])
    changed = (deleted!=chosen)
    freq,bound = resample(data,52827)
    buckets = []
    for k,mask in enumerate(chosen):
        active = counts[:,k]>0
        sensitivity = withstand(data[active,k,:].tolist(),mask,k,2)
        valid((sensitivity["minimum"]==1)==bool(changed[:,k].any()))
        masks = {str(j):sum(n0 for key,n0 in freq.items() if key[k]==j)
                 for j in range(1,16)}
        edge = {str(j):sum(n0 for key,n0 in freq.items() if key[k]&(1<<j))
                for j in range(4) if j!=k}
        buckets.append(dict(bucket=k,dialogs=int(active.sum()),positions=int(counts[:,k].sum()),
                            changed_single=int(changed[:,k].sum()),chosen=mask,breakdown=sensitivity,
                            repeats=masks,edges=edge))
    out = dict(dialogues=n,buckets=buckets,graphs=len(freq),same=freq[tuple(chosen)],draws=sum(freq.values()),
               largest_one_drop=int(changed.sum(1).max()),any_one_drop=int(changed.any(1).sum()),
               common=freq.most_common(10),limb_max=bound,seed=52827,
               code={p:sha256((HERE/p).read_bytes()).hexdigest() for p in
                     ("host_stability.py","HOST_STABILITY_PLAN.md","host_results.json")})
    print(json.dumps(out,indent=2,sort_keys=True))


if __name__=="__main__":
    main(Path(sys.argv[1]))
