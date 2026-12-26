"""Replay new public contexts only after verifying both worker model streams."""
import json
from pathlib import Path
import sys
from time import process_time_ns as cpu

import numpy as np

from ....data import require
from .. import fit
from ..factors.training import summarize
from .adapt import Scenario,execute,extended,panels
from .explore import REPEATS,CAPS,LAYOUTS,BENCH,STEPS
from .jobs import HERE,prepare


def mask(values):
    return values.astype(np.int64)@(1<<np.arange(values.shape[1]))


def first_candidate(d,live):
    chosen = live.argmax(axis=1)
    candidate = mask(d[:,chosen])
    counts = live.sum(axis=1)
    ones = d.astype(np.int64)@live.T
    sure = ((counts>0)&((ones==0)|(ones==counts))).all(axis=1)
    approved = np.where(sure,mask(ones>0),-1)
    require(np.all((approved<0)|(candidate==approved)),"consensus")
    return approved


def network(x,p,limit):
    if p is None:
        return np.full(len(x),-1,dtype=np.int64)
    hidden = np.tanh((2*x.astype(float)-1)@p[:192].reshape(24,8).T+p[192:216])
    logits = hidden@p[216:432].reshape(9,24).T+p[432:]
    return mask(logits[:,:limit]>=0)


def decisions(views,models,nets):
    dimensions = 4 if views[0].speed else 9
    x = np.array([v.bits for v in views],bool)
    d = fit.dictionary(x)
    proposals = {}
    for key,tables in models.items():
        proposals[key] = tuple(first_candidate(d,a[:dimensions]) for a in tables)
    gradient = {}
    for key,params in nets.items():
        name,k,_ = key
        agreed = proposals[0,name,k][-1]
        guessed = network(x,params,dimensions)
        gradient[key] = np.where(agreed==guessed,guessed,-1)
    return proposals,gradient


def audit(users,views,proposals,gradient):
    n = len(views)
    wanted = [set() for _ in views]
    for branch in (*proposals.values(),tuple(gradient.values())):
        for plan in branch:
            for i in np.flatnonzero(plan>=0):
                wanted[i].add(int(plan[i]))
    # Decisions and refusals were frozen before this independent strict reference.
    d = 16 if views[0].speed else 512
    shape = (n,d)
    approved = np.zeros(shape,bool)
    passed = np.zeros(shape,bool)
    equal = np.zeros(shape,bool)
    writes = np.zeros(shape,np.int64)
    modes = {"hand":[], "unchanged_core":[]}
    for i,(u,view) in enumerate(zip(users,views)):
        reference = fit.hand(view.bits) % d
        hit,w,final = execute(u,view,reference,True)
        old,prior,baseline = execute(u,view,reference,False)
        modes["hand"].append((hit,w,True))
        modes["unchanged_core"].append((old,prior,baseline==final))
        for a in sorted(wanted[i]):
            ok,w,state = execute(u,view,a,True)
            approved[i,a] = True
            passed[i,a] = ok
            equal[i,a] = state==final
            writes[i,a] = w
    reads = sum(v.count for v in views)
    controls = {}
    for label,items in modes.items():
        tests,execs,match = map(np.asarray,zip(*items))
        controls[label] = record(tests,match,execs,reads,n)
    aggregate = dict(unique_candidates=int(approved.sum()),raw_assertion_failures=int((approved&~passed).sum()),
                     changed_states=int((approved&~equal).sum()),initial_questions=reads,
                     candidate_calls=int(approved.sum()*(1+views[0].count)+writes.sum()))
    def count(plan):
        i = np.flatnonzero(plan>=0)
        a = plan[i]
        require(approved[i,a].all(),"replay coverage")
        return record(passed[i,a],equal[i,a],writes[i,a],reads,n)
    return controls,aggregate,count


def record(tests,match,writes,reads,n):
    checks = len(tests)
    calls = reads+checks+int(writes.sum())
    qualified = int((tests&match).sum())
    return dict(accepted=checks,rejected=n-checks,passed=qualified,
                failed=int((~tests).sum()),changed=int((~match).sum()),
                checks=checks,writes=int(writes.sum()),reads=reads,calls=calls)


def tally(rows,n):
    keys = ("passed","accepted","rejected","failed","changed","writes","calls")
    results = {k:summarize([r[k] for r in rows]) for k in keys}
    results["reads"] = rows[0]["reads"]
    results["first"] = rows[0]
    results["mean_calls"] = results["calls"]["mean"]/n
    successes = results["passed"]["mean"]
    results["calls_per_pass"] = results["calls"]["mean"]/successes if successes else None
    return results


def paired(x):
    return dict(**summarize(x),wins=int((x>0).sum()),losses=int((x<0).sum()),
                ties=int((x==0).sum()))


def evaluate(users,models,nets):
    start = cpu()
    views = [u.copy().ask() for u in users]
    n = len(views)
    proposals,net = decisions(views,models,nets)
    timing = dict(decisions_ns=cpu()-start)
    start = cpu()
    controls,checks,count = audit(users,views,proposals,net)
    timing["audit_ns"] = cpu()-start
    start = cpu()
    stats = {}
    gains = {}
    for cap in CAPS:
        success = {}
        for name in LAYOUTS:
            rows = [[count(z) for z in proposals[r,name,cap]] for r in range(REPEATS)]
            merged = [s[-1] for s in rows]
            item = tally(merged,n)
            item["single_ends"] = [summarize([s[j]["passed"] for s in rows]) for j in (0,1)]
            stats[name+str(cap)] = item
            success[name] = np.array([r["passed"] for r in merged])
        active = success["AGC"]+success["ACG"]
        gains[str(cap)] = {k:paired(active-2*success[k]) for k in ("CC","AUU","UU","UV","BB")}
        gains[str(cap)]["fixed_mixed"] = paired(active-success["GC"]-success["CG"])
        gains[str(cap)]["AUU_vs_UU_doubled"] = paired(2*(success["AUU"]-success["UU"]))
    grad = {}
    for name in BENCH:
        for cap in (16,24):
            grad[name+str(cap)] = {str(step):count(net[name,cap,step]) for step in STEPS}
    timing["aggregate_ns"] = cpu()-start
    better = all(gains[str(k)][m]["mean"]>0 for k in (12,16,24)
                 for m in ("fixed_mixed","CC","AUU"))
    return dict(n=n,controls=controls,audit=checks,methods=stats,doubled_gain=gains,
                neural=grad,consistent=better),timing


def study(repo):
    report,times,(joined,nets) = prepare(repo)
    require(report==json.loads((HERE/"lock.json").read_text()),"training lock")
    start = cpu()
    keys,_ = fit.sources(repo)
    recipes,metadata = panels(repo,keys)
    lib = extended(repo)
    times["score_input_ns"] = cpu()-start
    result = dict(inventory=metadata,panels={})
    for name,records in recipes.items():
        start = cpu()
        users = [Scenario(lib,r) for r in records]
        elapsed = cpu()-start
        panel,profile = evaluate(users,joined,nets)
        result["panels"][name] = panel
        times[name] = dict(init_ns=elapsed,**profile)
    return result,times


if __name__=="__main__":
    results,profile = study(Path(sys.argv[1]))
    print(json.dumps(profile,indent=2,sort_keys=True),file=sys.stderr)
    fit.emit(results)
