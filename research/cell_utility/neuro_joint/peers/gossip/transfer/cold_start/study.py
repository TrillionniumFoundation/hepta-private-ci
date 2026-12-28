"""Measure passive transfer separately from information unavailable anywhere."""
import json
from pathlib import Path
import sys

import numpy as np

from ..calendar.snapshots import MODES, SEEDS, cut, ledger, release, train
from ..calendar.study import STREAMS, SHAPE
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..sequence.events import records
from .causal import ARMS, EPS, broadcast, trial


def select(rows):
    strata = np.stack([r.strata for r in rows])
    home = np.zeros_like(strata,dtype=bool).reshape(len(rows),*SHAPE)
    for i,r in enumerate(rows):
        home[i,:,:,receivers(DOMAINS.index(r.domain))] = True
    history = np.array([r.prior_history for r in rows])[:,None]
    same = np.array([r.same for r in rows])[:,None]
    domains = np.array([r.domain for r in rows])[:,None]
    first = np.array([r.first for r in rows])[:,None]
    donor = strata==2
    empty = strata!=3
    groups = dict(overall=np.ones_like(strata,dtype=bool),global_empty=strata==0,
                  no_donor=strata==1,donor=donor,local=strata==3,
                  donor_same=donor&same,donor_other=donor&~same,
                  empty_history=empty&history, empty_no_history=empty&~history,
                  donor_history=donor&history,donor_no_history=donor&~history,
                  global_history=(strata==0)&history,global_no_history=(strata==0)&~history)
    for d in DOMAINS:
        groups[d] = np.broadcast_to(domains==d,strata.shape)
        groups[d+"_first8"] = groups[d]&first
        groups[d+"_donor"] = groups[d]&donor
    return {k:{name:value&mask for name,value in groups.items()}
            for k,mask in (("all",True),("home",home.reshape(len(rows),STREAMS)))}


def summarize(rows, cohorts):
    metrics = np.stack([r.metrics for r in rows])
    attribution = np.stack([r.attribution for r in rows])
    actions = np.array([row.actions for row in rows])
    summary = {}
    for name,mask in cohorts.items():
        n = int(mask.sum())
        if n==0:
            summary[name] = dict(count=0)
            continue
        avg = metrics[mask].mean(axis=0)
        avg = np.column_stack((avg,avg[:,1]+avg[:,2]*.5))
        scores = {k:v.tolist() for k,v in zip(ARMS,avg,strict=True)}
        delta = metrics[mask,ARMS.index("pool_h"),0]-metrics[mask,ARMS.index("history"),0]
        worse,better = int((delta>EPS).sum()),int((delta< -EPS).sum())
        cross,penalty = attribution[mask].mean(axis=0)
        check(abs(delta.mean()-cross-penalty)<EPS, "attribution drift")
        harm = dict(worse=worse,better=better,tied=n-worse-better,
                    harm=float(np.maximum(delta,0).mean()),
                    gain=float(np.maximum(-delta,0).mean()),
                    cross=float(cross),penalty=float(penalty),delta=float(delta.mean()))
        summary[name] = dict(count=n,starts=int(mask.any(axis=1).sum()),
                             actions=int(mask.sum(axis=1)@actions),scores=scores,paired=harm)
    check(sum(summary[k]["count"] for k in ("global_empty","no_donor","donor","local"))==
          summary["overall"]["count"],"partition")
    for subset in ("global_empty","no_donor","local"):
        if summary[subset]["count"]:
            check(summary[subset]["paired"]["tied"]==summary[subset]["count"], "unexpected effect")
    return summary


def judge(panel):
    failures = []
    for group in ("overall",*DOMAINS):
        table = panel[group]["scores"]
        for arm in ("history","calendar"):
            loss,hit = (np.array(table["pool_h"])-table[arm])[:2]
            if not (loss<0 if group=="overall" else loss<=.001):
                failures.append([group,arm,"brier",float(loss)])
            if hit<-.005:
                failures.append([group,arm,"hit",float(hit)])
    donor = panel["donor"]
    if not donor["count"] or donor["paired"]["delta"]>=0:
        failures.append(["donor","history","brier",donor.get("paired",{}).get("delta")])
    return failures


def costs(versions):
    totals = {k:[] for k in ("up","down","extra","directory","alone","ward","combined")}
    for j in range(4):
        for k in ("up","down","extra","directory","alone"):
            totals[k].append(sum(v[2][j][k] for v in versions.values()))
        ward = sum(v[0][SEEDS[j//2]].prices[j%2]["with_membership"] for v in versions.values())
        totals["ward"].append(ward)
        totals["combined"].append(ward+totals["extra"][-1])
    return dict(versions=len(versions),totals=totals,
                active=[[i["active"] for i in v[2]] for v in versions.values()])


def evaluate(streams, snapshots, minutes):
    rows = [r for stream in streams for r in trial(stream,snapshots,minutes)]
    panels = {name:summarize(rows,groups) for name,groups in select(rows).items()}
    return dict(traffic=costs(snapshots),scores=panels,
                failures={name:judge(x) for name,x in panels.items()})


def run(repo):
    raw,orders = ledger(repo)
    streams,visible = records(repo)
    results = {}
    for minutes in (1,5):
        stamps = sorted({cut(e.start,minutes) for s in streams for e in s})
        versions = {mode:{} for mode in MODES}
        cache = {}
        for step,stamp in enumerate(stamps):
            allowed = release(raw,stamp,cache)
            for mode in MODES:
                models = {s:train(allowed,orders,mode,s,step) for s in SEEDS}
                priors,cost = broadcast(models,step)
                versions[mode][stamp] = models,priors,cost
        results[str(minutes)] = {mode:evaluate(streams,states,minutes)
                                 for mode,states in versions.items()}
    return dict(columns=["brier","hit","tie","half_credit"],visibility=visible,
                results=results,passed=all(not v["failures"]["all"] for v in results["1"].values()))


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,allow_nan=False,indent=1))
