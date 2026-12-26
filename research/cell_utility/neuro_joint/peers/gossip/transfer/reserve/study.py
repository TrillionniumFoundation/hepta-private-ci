"""Excess costs against the frozen calendar and all-stream budget checks."""
import json
from pathlib import Path
import sys

import numpy as np

from ..calendar.snapshots import MODES, SEEDS
from ..cold_start.wire import N
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from .calendar import REGIMES, SIZE, prepare, replay
from .policy import ARMS, BUDGET, EPS, worst_interval


def report(values,mask):
    check(mask.shape==values.shape[:2],"audit mask")
    n = int(mask.sum())
    if not n:
        return dict(count=0)
    avg = values[mask].mean(axis=0)
    return dict(count=n,starts=int(mask.any(axis=1).sum()),
                changes={k:v.tolist() for k,v in zip(ARMS,avg,strict=True)})


def aggregate(streams,mode,old):
    columns = np.array_split(np.arange(SIZE),len(MODES))[MODES.index(mode)]
    all_rows = np.concatenate([s.metrics[:,columns] for s in streams])
    observed = np.concatenate([s.eligible[:,columns] for s in streams])
    domains = np.concatenate([s.domains for s in streams])
    selected = np.concatenate([s.early for s in streams])
    check(len(domains)==372 and int(selected.sum())==15, "historical airline cohort")
    def expand(mask):
        return np.broadcast_to(mask[:,None],observed.shape)
    home = np.zeros((len(domains),len(SEEDS),N),dtype=bool)
    for i,d in enumerate(domains):
        home[i,:,receivers(DOMAINS.index(d))] = True
    home = home.reshape(observed.shape)
    masks = dict(overall=np.ones_like(observed),donor=observed,airline15=expand(selected),
                 without15=expand(~selected),affected_without15=observed&expand(~selected),
                 non_airline=expand(domains!="airline"),home=home)
    for d in DOMAINS:
        masks[d] = expand(domains==d)
    panel = {k:report(all_rows,mask) for k,mask in masks.items()}
    # Read only the old published aggregates, after all predictions and bookings.
    for k in ("overall",*DOMAINS):
        prior = old[k]["scores"]["calendar"]
        main = panel[k]["changes"]["paced"]
        panel[k]["paced_total"] = [prior[0]+main[0],prior[1]+main[1],prior[3]+main[2]]
    statistics = {}
    for idx,name in enumerate(ARMS):
        by_domain = {k:max(float(r.metrics[r.domains==k,:,idx,0][:,columns].mean(axis=0).max())
                           for r in streams) for k in DOMAINS}
        statistics[name] = dict(
            worst_interval=max(float(r.intervals[columns,idx].max()) for r in streams),
            worst_reserved=max(float(worst_interval(r.reserved[:,columns,idx]).max()) for r in streams),
            worst_domain=by_domain,
            largest_step=float(all_rows[:,:,idx,0].max()),
            total_harm=float(np.maximum(0.,all_rows[:,:,idx,0]).mean()),
            total_benefit=float(np.maximum(0.,-all_rows[:,:,idx,0]).mean()))
    scores = panel["overall"]["changes"]
    overall = scores["paced"][0]
    tests = dict(material=overall<=-.0001,
                 no_nonairline_harm=panel["non_airline"]["changes"]["paced"][0]<=0,
                 beats_per_start=overall<scores["per_start"][0],
                 beats_uniform=overall<scores["uniform"][0],
                 domains=max(statistics["paced"]["worst_domain"].values())<=.001+EPS,
                 intervals=statistics["paced"]["worst_interval"]<=BUDGET+EPS)
    return dict(scores=panel,audit=statistics,tests=tests,passed=all(tests.values()))


def run(repo):
    source,snapshots,visibility = prepare(repo)
    records = {r:[replay(events,snapshots,r) for events in source] for r in REGIMES}
    cold = json.loads((Path(__file__).parents[1]/"cold_start"/"results.json").read_text())
    results = {}
    for regime,runs in records.items():
        m = 5 if regime=="five" else 1
        old = cold["results"][str(m)]
        result = {k:aggregate(runs,k,old[k]["scores"]["all"]) for k in MODES}
        cost = np.stack([v.cost for v,last in snapshots[m].values()]).sum(axis=0)
        for j,k in enumerate(MODES):
            check(cost[2*j:2*j+2].tolist()==old[k]["traffic"]["totals"]["extra"][::2],"counter drift")
        results[regime] = dict(modes=result,unsettled=[x.pending for x in runs],bytes=cost.tolist())
    return dict(columns=["excess","hit_gain","half_gain","mean_shift","share_shift_ge_.01"],
                visibility=visibility,results=results,
                passed=all(x["passed"] for x in results["minute"]["modes"].values()))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
