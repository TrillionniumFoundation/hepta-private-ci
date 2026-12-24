"""Label-free reconstruction at the receiver, archive-only evaluation."""
import json
from pathlib import Path
import sys

import numpy as np

from ..adapt.study import supplier
from ..horizon.cuts import read
from ..position.protocol import bins, epsilon, packet, release
from ..position.study import (BUDGETS, consumer, masks, measured, signals, summary,
                              supply, task_rows)
from ..source import DOMAINS, check
from ..suffix.study import subset
from .transform import forecasts


PRIMARY = "flow_half"
BASE = "raw_none"
PREVIOUS = Path(__file__).parents[1]/"position"/"results.json"


def prepare(repo):
    tables = [supply(repo,d)[0] for d in DOMAINS]
    parts = [supplier(repo,d)[0] for d in DOMAINS]
    panel = read(repo,"evaluation",False)[5]
    clients = [consumer(repo,d,subset(panel,[d]),[x for j,x in enumerate(parts) if j!=i])
               for i,d in enumerate(DOMAINS)]
    return tables,clients,panel


def issued(tables,b,rounds=0):
    version = max(rounds-1,0)
    removed = 3 if rounds else 0
    packets,truth = [],[]
    for j,t in enumerate(tables):
        draws = release(t[removed],4,b,j,version,rounds)
        messages = [packet(x,4,5,version) for x in draws]
        check(all(len(x)==27 for x in messages),"wire charge")
        packets.append(messages)
        truth.append(bins(t[removed],4))
    policies,checks,errors = {},{},{}
    for i,d in enumerate(DOMAINS):
        # No access to reference counts or labels from within forecasts().
        rows,checks[d] = forecasts(*(x for j,x in enumerate(packets) if j!=i),version)
        target = sum(x for j,x in enumerate(truth) if j!=i)
        for k,(prior,counts) in rows.items():
            policies.setdefault(k,[]).append(prior)
            errors.setdefault(k,{})[d] = float(np.mean(np.sum((counts-target)**2,axis=(1,2))))
        check(errors["flow_none"][d]>=0.,"audit error")
    raw,_ = signals(tables,4,5,b,rounds,version,removed)
    for a,c in zip(raw,policies[BASE],strict=True):
        check(np.array_equal(a,c),"raw probabilities changed")
    return policies,checks,errors


def stability(q):
    """Probability of identical top for two different simulation draws."""
    top = (q>=q.max(axis=1,keepdims=True)-1e-15).argmax(axis=1)
    counts = np.bincount(top)
    n = len(top)
    return dict(mode=float(counts.max()/n),unique=int((counts>0).sum()),
                agreement=float((counts*(counts-1)).sum()/(n*(n-1))) if n>1 else None)


def paired(a,b,meta):
    ids,groups,_ = meta
    differences = {}
    for name,idx in groups.items():
        d = task_rows(a,idx,ids).mean(axis=0)-task_rows(b,idx,ids).mean(axis=0)
        draws = np.random.default_rng(2412801).integers(0,len(d),(4000,len(d)))
        boot = d[draws].mean(axis=1)
        differences[name] = {k:[float(d[:,i].mean()),*np.quantile(boot[:,i],[.025,.975]).tolist()]
                             for i,k in enumerate(("hit","brier"))}
    return differences


def inspect(before,now):
    for d in now:
        for k,value in now[d].items():
            check(np.allclose(value,before[d][k],atol=1e-13,rtol=0),"old metric drift")


def evaluate(policies,targets,clients,meta,budgets):
    results,raw = {},{}
    for m in budgets:
        values = {name:measured(priors,targets,clients,m) for name,priors in policies.items()}
        raw[m] = values
        results[str(m)] = {name:summary(value,meta,m!=8) for name,value in values.items()}
    return results,raw


def claims(main):
    result = {}
    for m,reference in ((0,BASE),(16,"position146")):
        rows = main[str(m)]
        for d in ("overall",*DOMAINS):
            a = rows[PRIMARY][d]
            c = rows[reference][d]
            result[f"{m}_{d}"] = a["hit"]>=c["hit"]-.02 and a["brier"]<=c["brier"]+.005
    q = main["0"]
    base = q[BASE]["overall"]
    full = q["position146"]["overall"]
    result["recover_half"] = q[PRIMARY]["overall"]["hit"]>=(base["hit"]+full["hit"])/2
    result["reduce_brier"] = q[PRIMARY]["overall"]["brier"]<base["brier"]
    return result


def run(repo):
    old = json.loads(PREVIOUS.read_text())
    tables,clients,hidden = prepare(repo)
    fixed = signals(tables,9,16,0)[0]
    # Resolve all postprocessing of donor snapshots before scoring.
    arms = [(b,0) for b in (0,3,6,12,24)]+[(6*r,r) for r in (1,2,4)]
    issued_rows = {(b,r):issued(tables,b,r) for b,r in arms}
    panel = read(repo,"evaluation",True)[5]
    check((hidden.ids,hidden.inputs)==(panel.ids,panel.inputs) and
          not set(panel.tasks)&set.union(*(c[0] for c in clients)),"split or input drift")
    targets = [subset(panel,[d]) for d in DOMAINS]
    meta = masks(targets,clients)
    results = dict(coverage=old["coverage"],scenarios={})
    for (b,r),(policies,certificates,errors) in issued_rows.items():
        main = not r and b==6
        if main:
            policies["position146"] = fixed
        metrics,scores = evaluate(policies,targets,clients,meta,BUDGETS if not r else (0,16))
        if not r:
            for m in BUDGETS:
                base = old["fresh"]["panels"][str(m)]
                previous = base[f"g4_q5_b{b}"]
                inspect(previous,{k:metrics[str(m)][BASE][k] for k in previous})
                if main:
                    inspect(base["g9_q16_b0"],{k:metrics[str(m)]["position146"][k]
                                               for k in base["g9_q16_b0"]})
                    for k in ("local","uniform","pooled"):
                        metrics[str(m)][k] = base[k]
        else:
            prior = old["withdrawal"]["variants"][f"r{r}_b{b}"]["versions"][-1]["scores"]
            inspect(prior,metrics["16"][BASE])
        stability_by_domain = {k:{d:stability(q) for d,q in zip(DOMAINS,ps,strict=True)}
                               for k,ps in policies.items()}
        comparisons = {}
        for m in (0,16):
            rows = scores[m]
            comparisons[str(m)] = {k:paired(rows[PRIMARY],rows[k],meta)
                     for k in (rows if main else [BASE]) if k!=PRIMARY}
        results["scenarios"][f"r{r}_b{b}"] = dict(scores=metrics,paired=comparisons,
             certificates=certificates,mean_count_l2_squared=errors,cold_top=stability_by_domain,
             bytes_per_receiver=54*max(r,1),all_transmissions=162*max(r,1),
             epsilon=epsilon(b,max(r,1)) if b else None)
    results["tests"] = claims(results["scenarios"]["r0_b6"]["scores"])
    results["passed"] = all(results["tests"].values())
    return results


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
