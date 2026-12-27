"""An untrained endpoint never receives a hindsight model at its first start."""
import json
from pathlib import Path
import sys

import numpy as np

from ..compact.fields import N
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..sequence.events import records, schedule
from ..sequence.online import Gate, release_terms
from .coverage import audit, pricing, selections
from .snapshots import LEVELS, MODES, SEEDS, cut, ledger, predict, release, train


ARMS = ("refit", "ward", "half", "causal", "permissive_half")
SHAPE = (len(SEEDS),2,N)
STREAMS = int(np.prod(SHAPE))


def evaluate(p, strict, permissive, alpha, y):
    values = np.stack((p,p+strict,p+.5*strict,p+alpha*strict,p+.5*permissive),axis=-1)
    check(np.all((values >= -1e-12) & (values <= 1+1e-12)), "probabilities")
    target = y[:,None,None]
    hit = np.where(target,values>.5+1e-12,values<.5-1e-12)
    return np.stack((((values-target)**2).mean(axis=0),hit.mean(axis=0)),axis=-1)


def snapshot_forecast(active, inputs):
    parts = [predict(active[s],inputs) for s in SEEDS]
    return tuple(np.stack(x,axis=1).reshape(len(inputs.raw),-1) for x in zip(*parts,strict=True))


def run_trial(events, versions, minutes):
    calendar = schedule(events,"recorded")
    gate = Gate((STREAMS,1))
    pending = {}
    informative = np.zeros(STREAMS,dtype=np.int64)
    scores, cohorts, domains, weights = [], [], [], []
    for t,i in enumerate(calendar.order):
        current = events[i]
        for j in calendar.release[t]:
            old = events[calendar.order[j]]
            check(old.end < current.start and j<t, "future feedback")
            p, d = pending.pop(j)
            a,b = release_terms(p,d[...,None],old.observed)
            gate.settle(j,a,b)
            informative += (a[:,0] > 1e-14).astype(int)
        alpha = gate.begin()[0][:,0]
        stamp = cut(current.start,minutes)
        check(stamp <= current.start, "future snapshot")
        model = versions[stamp]
        p,d,weak = snapshot_forecast(model,current.panel.inputs)
        pending[t] = p,d
        table = evaluate(p,d,weak,alpha,current.panel.y)
        scores.append(table.reshape(*SHAPE,len(ARMS),2))
        levels = np.stack([model[s].levels for s in SEEDS])
        cohorts.append(np.broadcast_to(levels[:,None,:],SHAPE))
        domains.append(current.domain)
        weights.append(alpha.reshape(SHAPE))
    info = dict(settled=len(gate.seen),remaining=len(pending),peak=calendar.info["peak_pending"],
                effective_mean=float(informative.mean()),effective_min=int(informative.min()),
                effective_max=int(informative.max()),none_effective=int((informative==0).sum()))
    check(info["settled"]==calendar.info["before_final_start"] and
          info["settled"]+info["remaining"]==len(events),"pending trials")
    return np.stack(scores),np.stack(cohorts),np.array(domains),np.stack(weights),info


def metrics(rows):
    return {key:dict(brier=float(a),hit=float(b)) for key,(a,b) in zip(ARMS,rows,strict=True)}


def summary(scores,levels,weights,overall=False):
    # trial-start x ownership seed x layout x endpoint x arm x metric
    deployments = scores.mean(axis=(0,3)).reshape(-1,len(ARMS),2)
    average = deployments.mean(axis=0)
    comparisons, ok = {},np.ones(len(deployments),dtype=bool)
    for name in ("refit","half"):
        diff = deployments[:,ARMS.index("causal")]-deployments[:,ARMS.index(name)]
        loss,hit = diff.mean(axis=0)
        meets = diff[:,0]<0 if overall else diff[:,0]<=.001
        ok &= meets & (diff[:,1]>=-.005)
        comparisons[name] = dict(brier=float(loss),hit=float(hit),
                        brier_range=[float(diff[:,0].min()),float(diff[:,0].max())],
                        within=bool((loss<0 if overall else loss<=.001) and hit>=-.005))
    groups = {}
    for idx,key in enumerate(LEVELS):
        take = levels==idx
        if take.any():
            matrix = scores[take].mean(axis=0)
            if key=="empty":
                check(np.all(matrix[:,0]==.25) and np.all(matrix[:,1]==0), "cold tie")
            if key!="ready":
                check(np.array_equal(matrix[0],matrix[3]), "ungated peer forecast")
            groups[key] = dict(count=int(take.sum()),metrics=metrics(matrix))
    return dict(starts=len(scores),scores=metrics(average),comparisons=comparisons,
                cohorts=groups,weight=float(weights.mean()),
                within=all(v["within"] for v in comparisons.values())),ok


def evaluate_modes(streams,versions,minutes):
    runs = [run_trial(s,versions,minutes) for s in streams]
    scores,levels,domains,weights = [np.concatenate(items) for items in list(zip(*runs,strict=True))[:4]]
    masks = selections(domains)
    for d in DOMAINS:
        masks[d+"_first8"] = np.concatenate([(s[2]==d) & (np.cumsum(s[2]==d)<=8) for s in runs])
    home_score = np.stack([v[:,:,receivers(DOMAINS.index(d))] for d,v in zip(domains,scores,strict=True)])
    home_level = np.stack([v[:,:,receivers(DOMAINS.index(d))] for d,v in zip(domains,levels,strict=True)])
    home_weight = np.stack([v[:,:,receivers(DOMAINS.index(d))] for d,v in zip(domains,weights,strict=True)])
    result, all_passes = {}, {}
    for label, data, codes, alpha in (("all",scores,levels,weights),("home",home_score,home_level,home_weight)):
        panels, passes = {}, np.ones(4,dtype=bool)
        for k,mask in masks.items():
            panels[k],passed = summary(data[mask],codes[mask],alpha[mask],k=="overall")
            if k in (*DOMAINS,"overall"):
                passes &= passed
        result[label] = panels
        all_passes[label] = dict(joint=int(passes.sum()),deployments=len(passes),
                                 within=all(panels[k]["within"] for k in (*DOMAINS,"overall")))
    return dict(scores=result,passes=all_passes,traffic=pricing(versions,streams,minutes),
                receipts=[s[-1] for s in runs])


def run(repo):
    raw,orders = ledger(repo)
    streams,visible = records(repo)
    availability = {str(k):audit(raw,orders,streams,k) for k in (0,1,5)}
    results = {}
    for minutes in (1,5):
        times = sorted(set(cut(e.start,minutes) for s in streams for e in s))
        partitions = {m:{} for m in MODES}
        cache = {}
        for step,t in enumerate(times):
            current = release(raw,t,cache)
            for mode in MODES:
                partitions[mode][t] = {s:train(current,orders,mode,s,step) for s in SEEDS}
        check(len(cache)==availability[str(minutes)]["released"],"snapshot ledger")
        results[str(minutes)] = {m:evaluate_modes(streams,versions,minutes)
                                for m,versions in partitions.items()}
    return dict(availability=availability,visibility=visible,results=results,
                passes=all(x["passes"]["all"]["within"] for x in results["1"].values()))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
