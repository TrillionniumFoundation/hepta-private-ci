"""Net benefit, paired comparisons and ex-post fixed-weight feasibility."""
from dataclasses import asdict
import json
from pathlib import Path
import sys

import numpy as np

from ..gates.study import holm, sign_test, within
from ..policy import load
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..study import task_scores
from .certificate import Curve, certificate
from .train import ARMS, LAYOUTS, METHODS, REGIMES, SEEDS, freeze, predict


PRIMARY = "ward_reliable"
STATIC = ("ward_refit", "ward_pure", "ward_half")
EVIDENCE = ("ward_refit", "ward_half", "random_reliable")


def pair_terms(inputs, difference, y, base):
    # Direct means of quadratic distance and improvement. No gate choice here.
    raw = difference[:, :, 0]
    residual = y[:, None]-base
    values = np.stack((raw**2, raw*(2*residual-raw)), axis=-1)
    result = np.zeros((inputs.n, LAYOUTS, 2))
    np.add.at(result, inputs.task, values)
    sizes = np.bincount(inputs.task, minlength=inputs.n)
    check((sizes > 0).all(), "empty score trial")
    return result / sizes[:,None,None]


def decomposition(a, g, alpha):
    shift = alpha-.5
    return np.stack((a[..., None]*shift**2, g[..., None]*shift), axis=-1)


def score(policy, i, trials):
    scores, moments = [], []
    for trial in trials:
        values, difference = predict(policy, i, trial.inputs)
        y = trial.y
        metrics = task_scores(trial.inputs, y, values.reshape(len(y), -1))
        scores.append(metrics.reshape(trial.inputs.n, LAYOUTS, len(ARMS), 2))
        moments.append(pair_terms(trial.inputs, difference, y, values[:, :, 0]))
    data = np.stack(scores).mean(axis=0)
    terms = np.stack(moments).mean(axis=0)
    a, g = terms[...,0], terms[...,1]
    split = decomposition(a, g, policy.weights[i,:,0,:])
    diff = data[:, :, :len(METHODS), 0] - data[:, :, ARMS.index("ward_half"), 0, None]
    check(np.allclose(split[...,0]-split[...,1], diff, rtol=0, atol=1e-12), "net identity")
    return data, terms, split


def strata(policy, d, trials):
    ids = receivers(d)
    observations = [score(policy, i, trials) for i in ids]
    tables = [np.stack(x) for x in zip(*observations, strict=True)]
    weights = policy.weights[ids, :, 0]
    tables.extend((weights, weights**2, policy.held_change[ids, :, 0]))
    counts = policy.group.fit_trials[ids]
    heavy = policy.group.heavy[ids]
    kinds = dict(equal=np.ones(len(ids)), trial_weighted=counts)
    if heavy.any():
        check(heavy.sum() == 1 and (counts[~heavy] == 1).all(), "skewed ownership")
        kinds.update(heavy=heavy, small=~heavy)
    return {g: tuple(np.average(t, axis=0, weights=w) for t in tables) for g,w in kinds.items()}


def summarize(items):
    data, terms, split, weights, squares, held = [np.stack(x) for x in zip(*items, strict=True)]
    tasks = data.mean(axis=(0,2))
    deployments = data.mean(axis=1)
    n = len(tasks)
    draws = np.random.default_rng(2412267).integers(0, n, (4000,n))
    bootstrap = np.zeros((len(draws),n))
    np.add.at(bootstrap, (np.arange(len(draws))[:,None],draws), 1/n)
    metrics = {name: dict(brier=float(x), hit=float(y)) for name,(x,y)
               in zip(ARMS, tasks.mean(axis=0), strict=True)}

    def compare(left, right):
        i,j = ARMS.index(left), ARMS.index(right)
        d = tasks[:, i]-tasks[:, j]
        ci = np.quantile(bootstrap @ d, [.025,.975], axis=0)
        amount = deployments[:,:,i]-deployments[:,:,j]
        out = dict(brier=float(d[:,0].mean()), hit=float(d[:,1].mean()),
                   brier_interval=ci[:,0].tolist(), hit_interval=ci[:,1].tolist(),
                   passes=int(within(amount).sum()), within=bool(within(d.mean(axis=0))),
                   brier_range=[float(amount[...,0].min()), float(amount[...,0].max())],
                   hit_range=[float(amount[...,1].min()), float(amount[...,1].max())])
        if left == PRIMARY and right in EVIDENCE:
            out["sign"] = sign_test(d[:,0])
        return out

    paired = {k: compare(PRIMARY,k) for k in ARMS if k != PRIMARY}
    average = split.mean(axis=(0,1,2))
    net = {}
    for j, method in enumerate(METHODS):
        penalty, alignment = average[j]
        delta = compare("ward_"+method, "ward_half")
        check(abs(penalty-alignment-delta["brier"]) < 1e-12, "averaged identity")
        first = float(weights[...,j].mean())
        second = float(squares[...,j].mean())
        net[method] = dict(mean=first, sd=max(0.,second-first**2)**.5,
                           held_delta=float(held[...,j].mean()), cost=float(penalty),
                           alignment=float(alignment), score=delta)
    a,g = map(float, terms.mean(axis=(0,1,2)))
    curve = Curve(metrics["ward_refit"]["brier"], a, g)
    for j, method in enumerate(METHODS[:5]):
        check(abs(curve.risk(j/4)-metrics["ward_"+method]["brier"]) < 1e-12, "constant loss")
    passed = np.logical_and.reduce([within(deployments[:,:,ARMS.index(PRIMARY)]
                                         - deployments[:,:,ARMS.index(k)]) for k in STATIC])
    return dict(metrics=metrics, paired=paired, net=net, curve=asdict(curve),
                within=all(paired[k]["within"] for k in STATIC)), passed


def evaluate(policies, tests):
    domains, joint = {}, {}
    for d,name in enumerate(DOMAINS):
        (trials,) = zip(*tests[4*d:4*d+4], strict=True)
        rows = [strata(policy,d,trials) for policy in policies]
        domains[name] = {}
        for group in rows[0]:
            domains[name][group], mask = summarize([row[group] for row in rows])
            joint[group] = joint.get(group, True) & mask
    summary = {g: dict(within=all(r[g]["within"] for r in domains.values()),
                       passes=int(mask.sum()), deployments=mask.size, per_seed=mask.sum(axis=1).tolist())
               for g,mask in joint.items()}
    return dict(domains=domains, summary=summary, receipts=[p.info for p in policies])


def evidence(main):
    tests = [r["paired"][k] for r in main.values() for k in EVIDENCE]
    check(len(tests) == 27, "test family")
    adjusted = holm([row["sign"]["p"] for row in tests])
    for t,p in zip(tests,adjusted,strict=True):
        t["sign"]["adjusted"] = float(p)
        t["evidence"] = bool(t["brier"] < 0 and t["brier_interval"][1] < 0 and
                             t["hit"] >= -.005 and p <= .05)
    return {key: all(row["paired"][k]["evidence"] for k in EVIDENCE) for key,row in main.items()}


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {m: [freeze(training,m,s) for s in SEEDS] for m in REGIMES}
    del training
    tests, _ = load(repo, "score")
    output = {mode: evaluate(policies, tests) for mode,policies in fixed.items()}
    main = {f"{k}.{d}.{g}": row for k,v in output.items()
            for d,r in v["domains"].items() for g,row in r.items() if g in ("equal", "small")}
    price = max(r["prices"]["ward"]["total"] for mode in output.values() for r in mode["receipts"])
    curves = {name: Curve(**row["curve"]) for name,row in main.items()}
    return dict(regimes=output, max_bytes=price, evidence=evidence(main),
                passes=all(row["within"] for row in main.values()) and price <= 14523,
                fixed=certificate(curves,False), oracle=certificate(curves,True),
                tasks={name: tests[4*d][0].inputs.n for d,name in enumerate(DOMAINS)})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
