"""Predict all proposals and refusal decisions before independent state checks."""
import json
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np

from ....data import require
from .. import fit
from ..simulator import Local
from ..queries.audit import run
from .model import propose
from .training import HERE,CAPS,LAYOUTS,REPEATS,prepare,summarize


def forecast(users,models):
    x = np.array([u.copy().read() for u in users],bool)
    batches = {}
    for key,(left,right,net) in models.items():
        methods = propose(x,left,right)
        if key[2]==0:
            y = np.zeros(len(x),np.int64) if net is None else np.array([net.choose(row) for row in x])
            methods["network"] = (y,methods["merged"][1])
        batches[key] = {name:(mask,mask==certificate) for name,(mask,certificate) in methods.items()}
    return x,batches


def audit(users,x,batches):
    """Cache only exact repeats on the same mock. Keep failed checks as failures."""
    requested = [set() for _ in users]
    for methods in batches.values():
        for guess,approved in methods.values():
            for i in np.flatnonzero(approved):
                requested[i].add(int(guess[i]))
    target = np.empty(len(users),np.int64)
    # -1 refused or not evaluated, 0 failed, 1 successful with no state drift.
    outcomes = np.full((len(users),512),-1,np.int8)
    cost = reference_cost = 0
    for i,u in enumerate(users):
        baseline,reference = run(u,fit.Policy(True,fit.hand))
        require(baseline.passed,"strict reference")
        reference_cost += baseline.calls
        target[i] = sum(1<<j for j in baseline.first)
        for action in sorted(requested[i]):
            def selected(view):
                require(np.array_equal(x[i],view),"fresh public answers")
                return action
            row,_ = run(u,fit.Policy(True,selected),reference=reference)
            outcomes[i,action] = int(row.passed and not row.differences)
            cost += row.calls
    require(reference_cost==1847,"reference requests")
    return target,outcomes,dict(reference_calls=reference_cost,initial_queries=len(users)*5,
                                distinct_replays=int((outcomes>=0).sum()),replay_calls=cost,
                                failed_checks=int((outcomes==0).sum()))


def metrics(guess,approved,target,outcomes):
    correct = guess==target
    diff = fit.SIZES[guess^target]
    test = outcomes[np.arange(len(target)),guess]
    require((test[approved]>=0).all(),"missed accepted action")
    passed = approved & (test==1)
    calls = 5*len(target)+int(approved.sum())+int(fit.SIZES[guess[approved]].sum())
    return dict(raw=int(correct.sum()),bit_errors=int(diff.sum()),
                accepted=int(approved.sum()),passed=int(passed.sum()),
                failed=int((approved & ~passed).sum()),calls=calls),passed


def compare(rows):
    return dict(**summarize(rows),wins=int((rows>0).sum()),losses=int((rows<0).sum()),
                ties=int((rows==0).sum()))


def summarize_batches(batches,target,outcomes):
    records,pairing,scores = {},{},{}
    for cap in CAPS:
        for layout in LAYOUTS:
            name = f"{layout}{cap}"
            rows = {}
            passed = {}
            for r in range(REPEATS):
                masks = {}
                for key,proposal in batches[cap,layout,r].items():
                    record,ok = metrics(*proposal,target,outcomes)
                    masks[key] = ok
                    rows.setdefault(key,[]).append(record)
                passed.setdefault("beyond_both",[]).append(int((masks["merged"] &
                                    ~masks["left"] & ~masks["right"]).sum()))
                passed.setdefault("lost_from_either",[]).append(int((~masks["merged"] &
                                    (masks["left"] | masks["right"])).sum()))
            records[name] = {}
            for model,items in rows.items():
                stats = {k:summarize([b[k] for b in items]) for k in items[0]}
                stats["repeats"] = len(items)
                stats["first_passed"] = items[0]["passed"]
                stats["first_raw"] = items[0]["raw"]
                records[name][model] = stats
                scores[cap,layout,model] = np.array([v["passed"] for v in items])
            a = scores[cap,layout,"merged"]
            pairing[name] = {key:summarize(items) for key,items in passed.items()}
            for control in ("left","right","average","stump","constant"):
                pairing[name]["vs_"+control] = compare(a-scores[cap,layout,control])
    paired = {}
    for cap in CAPS:
        # Sum of the two directions to avoid rounding half-task extrema.
        total = scores[cap,"GC","merged"]+scores[cap,"CG","merged"]
        paired[str(cap)] = {control:compare(total-2*scores[cap,control,"merged"])
                            for control in ("UU","UV","GG","CC")}
        twin = scores[cap,"GC","average"]+scores[cap,"CG","average"]
        paired[str(cap)]["mean_forecast"] = compare(total-twin)
    better = all(q[c]["mean"]>0 for q in paired.values() for c in ("UU","UV","GG","CC"))
    return dict(methods=records,paired=pairing,doubled_differences=paired,
                consistent_mixed_advantage=better)


def study(repo):
    lock,times,(models,lib,cases) = prepare(repo)
    require(lock==json.loads((HERE/"lock.json").read_text()),"training and policy lock")
    start = clock()
    users = [Local(lib,c) for c in cases["four"]+cases["many"]]
    x,batches = forecast(users,models)
    times["predict_ns"] = clock()-start
    start = clock()
    target,outcomes,checks = audit(users,x,batches)
    times["audit_ns"] = clock()-start
    start = clock()
    results = summarize_batches(batches,target,outcomes)
    results["audit"] = dict(**checks,tasks=len(users),hand_passed=len(users))
    times["summarize_ns"] = clock()-start
    return results,times


if __name__=="__main__":
    value,times = study(Path(sys.argv[1]))
    print(json.dumps(times,sort_keys=True,indent=2),file=sys.stderr)
    fit.emit(value)
