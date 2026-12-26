from statistics import median

import numpy as np

from ..direct_affine.study import filtered
from ..direct_affine.guard import probabilities
from ..direct_few.study import partition
from ..direct_few.wire import calibrate
from ..direct_moments.replay import tick,delta
from ..direct_telecom.freeze import PRIMARY
from ..teacher_transfer.scoring import group
from ..model import check
from .count import BRANCHES,REGIMES,fit,mark,reference


SEED = 24123129
DRAWS = 20000
ARM = "last_task"
CONTROLS = ("last_event","prevalence","calibration")
IMAGES = ("hia","c","python")


def train(blocks,kind,regime,kernels,index):
    old = None
    procedures = dict(kernels,python=reference)
    samples = {k:[] for k in IMAGES}
    for r in range(4):
        for j in range(3):
            name = IMAGES[(index+r+j)%3]
            evidence,clock = fit(blocks,kind,regime,procedures[name])
            if old is None:
                old = evidence
            check(evidence==old,"independent fit")
            if r:
                samples[name].append([*clock["fit"],clock["kernel"],*clock["diagnostics"]])
    times = {name:[median(row) for row in zip(*measurements,strict=True)]
             for name,measurements in samples.items()}
    return old,times


def score(p,y,ids,keep):
    check(len(p)==len(y) and np.isfinite(p).all() and np.all((p>=0.)&(p<=1.)),"probabilities")
    brier = group((p-y)**2,ids)
    return dict(brier=float(brier.mean()),hit=float(group((p>.5)==y,ids).mean()),
                clean_brier=float(group((p[keep]-y[keep])**2,ids[keep]).mean()),
                clean_hit=float(group((p[keep]>.5)==y[keep],ids[keep]).mean()),
                called=float(group(p>.5,ids).mean()),miss=int(((p<=.5)&(y==1)).sum()),
                false=int(((p>.5)&(y==0)).sum())),brier


def calibration(query,keep,models,previous):
    design,y,ids = query
    result = []
    for k,path in models.items():
        p = np.clip(design@path[PRIMARY],0.,1.)
        proof = previous["certificates"][k]
        pred = probabilities(p,(proof["intercept"],proof["slope"]))
        scores,losses = score(pred,y,ids,keep)
        prior = previous["paths"][k]["guard"]
        check(all(scores[j]==v for j,v in prior.items()),"previous model")
        result.append(losses)
    return np.mean(result,axis=0)


def compare(losses):
    diffs = np.column_stack([losses[ARM]-losses[k] for k in CONTROLS])
    check(diffs.shape==(50,3),"whole tasks")
    samples = np.random.default_rng(SEED).integers(0,50,(DRAWS,50))
    changes = diffs[samples].mean(axis=1)
    bounds = np.quantile(changes,[.025/36,1-.025/36],axis=0)
    return {k:dict(delta=float(d.mean()),wins=int((d<0).sum()),losses=int((d>0).sum()),
                   interval=ci.tolist()) for k,d,ci in zip(CONTROLS,diffs.T,bounds.T,strict=True)}


def panel(table,reverse,n,index,models,prior,kernels):
    start = tick()
    blocks,query,summary = partition(table,reverse,n)
    check(summary==prior["split"],"support")
    keep,detail = filtered(table,n,reverse,query)
    check(detail==summary["evaluation"],"exclusion")
    a,y,ids = query
    owners = ids%8
    m,cost = calibrate(blocks,"task")
    check(cost==prior["ledger"]["guard"],"same fees")
    before = tick()
    records,times = {},{}
    for j,kind in enumerate(BRANCHES):
        for method in REGIMES:
            key = kind+"_"+method
            record,times[key] = train(blocks,kind,method,kernels,index+j)
            check(record["ledger"]==cost,"matched payment")
            records[key] = record
    after = tick()
    loss = {}
    prev,loss["prevalence"] = score(np.full(len(y),m[0]),y,ids,keep)
    check(all(prev[k]==v for k,v in prior["scores"]["task"].items()),"task rate")
    loss["calibration"] = calibration(query,keep,models,prior)
    checked = tick()
    scores,usage = {},{}
    for key,v in records.items():
        kind = key.split("_")[0]
        t = tick()
        bits = mark(a[:,1:],kind)
        p = np.asarray(v["shared"])[bits]
        local = np.asarray(v["local"])[owners,bits]
        elapsed = tick()
        remote,loss[key] = score(p,y,ids,keep)
        private,_ = score(local,y,ids,keep)
        scores[key] = dict(shared=remote,local=private,branch=[int((bits==i).sum()) for i in (0,1)])
        usage[key] = dict(query=delta(t,elapsed),metrics=delta(elapsed,tick()))
    check(abs(scores["constant_task"]["shared"]["brier"]-prev["brier"])<1.e-4,"constant drift")
    compared = compare(loss)
    clocks = dict(prepare=delta(start,before),train=delta(before,after),rebuild=delta(after,checked),
                  score=delta(checked,tick()),times=times,query=usage)
    controls = {k:prior["scores"][k] for k in ("plain","full","local","guard")}
    controls["prevalence"] = prev
    return dict(split=summary,records=records,scores=scores,compared=compared,controls=controls),clocks
