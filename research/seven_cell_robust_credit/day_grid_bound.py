"""Exact post-evaluation reachability on 4097 shared or 4097^2 two-clock choices."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from day_grid_cpu import generate
from fremont_daily import check, wire

HERE = Path(__file__).resolve().parent
WEIGHTS = 4097


def read(name):
    return json.loads((HERE/name).read_bytes())


def candidate(x,y,loss,hits):
    # Compare total loss first, then maximum hits, then smallest pair.
    return [int(loss), -int(hits), int(x), int(y)]


def better(best, key, mask, loss, hits, xs, ys):
    positions = np.flatnonzero(mask.ravel())
    if not positions.size:
        return
    values = loss.ravel()
    i = positions[values[positions].argmin()]
    positions = positions[values[positions]==values[i]]
    j = positions[hits.ravel()[positions].argmax()]
    x,y = np.unravel_index(j,loss.shape)
    item = candidate(xs[x],ys[y],values[j],hits[x,y])
    if best[key] is None or best[key] > item:
        best[key] = item


def sweep(a,baseline,limits):
    names = ("any","keep_hits","net","performance","also_gap_hits")
    total = dict.fromkeys(names,0)
    best = dict.fromkeys(names)
    largest = [0,0]
    hist = np.zeros((10,10),dtype=np.int64)
    # Baseline shape [2,9], scores [9,2,4097,2].
    def step(first,last):
        xs = np.arange(first,last)
        ys = np.arange(WEIGHTS)
        x = a[:,0,first:last,None,:]
        y = a[:,1,None,:,:]
        loss = x[...,0] + y[...,0]
        hits = x[...,1] + y[...,1]
        cost = loss.sum(axis=0)
        good = hits.sum(axis=0)
        blocks = loss.reshape(3,3,len(xs),len(ys)).sum(axis=1)
        wins = [(loss < base[:,None,None]).sum(axis=0) for base in baseline]
        hist[:] += np.bincount((10*wins[0]+wins[1]).ravel(),minlength=100).reshape(10,10)
        cube = [(blocks < base.reshape(3,3).sum(axis=1)[:,None,None]).all(axis=0)
                for base in baseline]
        unrestricted = np.ones_like(cost,dtype=bool)
        keep = good >= limits[0]
        net = keep & (cost < limits[1])
        passed = net & (wins[0]>=7) & (wins[1]>=7) & cube[0] & cube[1]
        masks = [unrestricted,keep,net,passed,passed & (good>=limits[2])]
        for i,w in enumerate(wins):
            largest[i] = max(largest[i],int(w.max()))
        for key,mask in zip(names,masks,strict=True):
            total[key] += int(mask.sum())
            better(best,key,mask,cost,good,xs,ys)
    for first in range(0,WEIGHTS,64):
        step(first,min(WEIGHTS,first+64))
    check(total["any"] == WEIGHTS**2 == int(hist.sum()))
    return dict(total=total, best=best, maximum_wins=largest, histogram=hist.tolist())


def one(a,base,limits):
    panel = a.sum(axis=1)
    cost,good = panel.sum(axis=0).T
    wins = [(panel[:,:,0]<b[:,None]).sum(axis=0) for b in base]
    blocks = panel[:,:,0].reshape(3,3,WEIGHTS).sum(axis=1)
    keep = good>=limits[0]
    net = keep & (cost<limits[1])
    ga = net & (wins[0]>=7) & (wins[1]>=7)
    for b in base:
        ga &= (blocks<b.reshape(3,3).sum(axis=1)[:,None]).all(axis=0)
    masks = dict(any=np.ones(WEIGHTS,dtype=bool), keep_hits=keep, net=net, performance=ga,
                 also_gap_hits=ga & (good>=limits[2]))
    best = {k:min((candidate(j,j,cost[j],good[j]) for j in np.flatnonzero(v)),default=None)
            for k,v in masks.items()}
    return dict(best=best,total={k:int(v.sum()) for k,v in masks.items()},
                maximum_wins=[int(v.max()) for v in wins])


def report(raw, meta):
    check(len(raw)==meta["bytes"] and sha256(raw).hexdigest()==meta["sha256"])
    a = np.frombuffer(raw,dtype="<u4").astype(np.int64).reshape(9,2,WEIGHTS,2)
    earlier = read("daycenter_check.json")
    prior = read("daily_check.json")
    deployed = read("daycenter_c.json")
    years = [str(i) for i in range(2016,2025)]
    diag = a.sum(axis=1)
    for name,w in zip(["gap","eighth","quarter","half","full"],[0,512,1024,2048,4096],strict=True):
        check(diag[:,w].tolist() == [[earlier["fixed"][y][name][k] for k in ("loss","hits")] for y in years])
    reference = [deployed[s]["E"]["years"] for s in ("gap","auto")]
    base = np.array([[r[y]["loss"] for y in years] for r in reference])
    hit = max(sum(r[y]["hits"] for y in years) for r in reference)
    low = min(sum(v["fixed"][y][n]["loss"] for y in years)
              for v in [earlier,prior] for n in v["fixed"]["2016"])
    gap = sum(earlier["fixed"][y]["gap"]["hits"] for y in years)
    limits = [hit,low,gap]
    shared = one(a,base,limits)
    split = sweep(a,base,limits)
    for key,n in shared["total"].items():
        check(split["total"][key]>=n)
        if n:
            check(split["best"][key]<=shared["best"][key])
    year_minima = dict(shared=diag[:,:,0].min(axis=1).tolist(),
                       split=a[:,:,:,0].min(axis=2).sum(axis=1).tolist())
    return dict(inputs=meta,limits=limits,shared=shared,split=split,per_year=year_minima)


if __name__=="__main__":
    root = Path(sys.argv[1])
    path = Path("independent_grid.bin")
    meta = generate(root,path)
    sys.stdout.buffer.write(wire(report(path.read_bytes(),meta)))
