from fractions import Fraction as F
from itertools import product

import numpy as np

from ..direct_affine.study import filtered
from ..direct_branch.count import mark
from ..direct_branch.study import score
from ..direct_few.study import partition
from ..direct_moments.replay import tick,delta
from ..model import check
from .states import MODES,REGIMES,states
from .wire import paired


SEED = 24123131
DRAWS = 20000
MAIN = "first_task_parent"
RANDOM = "hash_task_parent"
CONTROLS = ("last","hash","local")
NAMES = ["_".join((k,r,s)) for k,r,s in product(MODES,REGIMES,("raw","parent"))]


def grouped(bits,y,ids):
    total = [F(0)]*8
    groups = np.unique(ids)
    for k in groups:
        cells = 2*bits[ids==k]+y[ids==k].astype(int)
        counts = np.bincount(cells,minlength=8)
        for j,c in enumerate(counts):
            total[j] += F(int(c),len(cells)*len(groups))
    return total


def certificate(mass,chosen,ideal,radii):
    probabilities = [F(float(v)) for v in chosen]
    def risk(values):
        return sum(mass[2*j]*p*p+mass[2*j+1]*(1-p)**2 for j,p in enumerate(values))
    limits = [min(F(1),r+F(1,2**52)) for r in radii]
    high = sum((mass[2*j]+mass[2*j+1])*v*(2-v) for j,v in enumerate(limits))
    target = risk(ideal)
    actual = risk(probabilities)
    check(abs(actual-target)<=high,"actual query loss")
    return dict(actual=float(actual),exact=float(target),delta=float(actual-target),bound=float(high))


def contrast(losses):
    diffs = np.column_stack([losses["primary"]-losses[k] for k in CONTROLS])
    check(diffs.shape==(50,3),"tasks")
    indices = np.random.default_rng(SEED).integers(0,50,(DRAWS,50))
    trials = diffs[indices].mean(axis=1)
    intervals = np.quantile(trials,[.025/36,1-.025/36],axis=0)
    return {k:dict(delta=float(v.mean()),wins=int((v<0).sum()),losses=int((v>0).sum()),
                   interval=bounds.tolist()) for k,v,bounds in zip(CONTROLS,diffs.T,intervals.T,strict=True)}


def panel(table,reverse,n,index,kernels,baseline):
    start = tick()
    blocks,query,info = partition(table,reverse,n)
    keep,detail = filtered(table,n,reverse,query)
    check(info==baseline["split"] and detail==info["evaluation"],"earlier panels")
    a,y,ids = query
    rows = a[:,1:]
    old = baseline["records"]["last_task"]
    rate,previous = score(np.asarray(old["shared"])[mark(rows,"last")],y,ids,keep)
    check(rate==baseline["scores"]["last_task"]["shared"],"one-bit predictions")
    cases,timing,losses = {},{},dict(last=previous)
    before = tick()
    for j,name in enumerate(NAMES):
        key,regime,smooth = name.split("_")
        trained,clocks = paired(blocks,key,regime,int(smooth=="parent"),kernels,index+j)
        fit,chosen,ideal,radii = trained
        check(fit["ledger"]==old["ledger"],"charge")
        t = tick()
        bits = states(rows,key)
        shared = np.asarray(fit["shared"])[bits]
        local = np.asarray(fit["tables"])[ids%8,bits]
        predicted = tick()
        summary,v = score(shared,y,ids,keep)
        personal,q = score(local,y,ids,keep)
        if name==MAIN:
            losses.update(primary=v,local=q)
        elif name==RANDOM:
            losses.update(hash=v)
        observed = np.bincount(bits,minlength=4)
        absent = int(observed@np.asarray(fit["absent"],int))
        support = np.asarray(fit["support"],int).reshape(8,4,2).sum(axis=2)
        missing = int((support[ids%8,bits]==0).sum())
        measured = tick()
        proof = certificate(grouped(bits,y,ids),chosen,ideal,radii)
        check(abs(proof["actual"]-summary["brier"])<1.e-12,"float evaluation")
        cases[name] = dict(fit=fit,shared=summary,local=personal,certificate=proof,
                           query=observed.tolist(),missing=absent,local_missing=missing)
        timing[name] = dict(fits=clocks,query=delta(t,predicted),score=delta(predicted,measured),
                            audit=delta(measured,tick()))
    fitted = tick()
    tests = contrast(losses)
    clocks = dict(prepare=delta(start,before),cases=timing,all_paths=delta(before,fitted),
                  resampling=delta(fitted,tick()))
    return dict(split=info,cases=cases,compared=tests,previous=rate,
                controls={k:baseline["controls"][k] for k in ("guard","plain","full")}),clocks
