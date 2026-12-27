"""Paired decisions on whole, previously exposed score tasks."""
import json
from math import comb
from pathlib import Path
import sys

import numpy as np

from ..policy import load
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..study import task_scores
from .train import (ARMS, GATED, GATES, OPTIONS, REGIMES, SEEDS, freeze, predict)


TARGET = "ward_continuous"
STATIC = ("refit", "ward", "half")
EVIDENCE = ("refit", "local_continuous", "random_continuous", "mixed_continuous")


def sign_test(delta):
    wins = int(np.sum(delta < -1e-12))
    losses = int(np.sum(delta > 1e-12))
    n = wins + losses
    tails = 2*sum(comb(n, j) for j in range(min(wins, losses)+1))
    return dict(wins=wins, losses=losses, ties=len(delta)-n, p=min(1., tails/2**n))


def holm(p):
    n = len(p)
    order = np.argsort(p, kind="stable")
    sorted_p = np.asarray(p)[order]
    check(np.all((sorted_p >= 0) & (sorted_p <= 1)), "bad p value")
    values = np.minimum(1., np.maximum.accumulate(np.arange(n, 0, -1)*sorted_p))
    answer = np.empty(n)
    answer[order] = values
    return answer


def score(policy, i, trials):
    task = []
    for panel in trials:
        values = predict(policy, i, panel.inputs)
        losses = task_scores(panel.inputs, panel.y, values.reshape(len(panel.y), -1))
        task.append(losses.reshape(panel.inputs.n, *values.shape[1:], 2))
    result = np.stack(task).mean(axis=0)
    check(np.isfinite(result).all(), "missing score task")
    return result


def strata(policy, d, trials):
    ids = receivers(d)
    table = np.stack([score(policy, i, trials) for i in ids])
    trials = policy.group.fit_trials[ids]
    heavy = policy.group.heavy[ids]
    types = dict(equal=np.ones(len(ids)), trial_weighted=trials)
    if heavy.any():
        check(heavy.sum() == 1 and (trials[~heavy] == 1).all(), "skewed ownership")
        types.update(heavy=heavy, small=~heavy)
    return {name: (np.average(table, axis=0, weights=mass), policy.weights[ids],
                   policy.cv_delta[ids], mass/mass.sum()) for name, mass in types.items()}


def within(diff):
    return (diff[..., 0] <= .001) & (diff[..., 1] >= -.005)


def weights(data):
    # seed, receiver, layout, candidate, gate. Match score receiver weights.
    _, alpha, delta, mass = [np.stack(part) for part in zip(*data, strict=True)]
    w = np.broadcast_to(mass[:, :, None], alpha.shape[:3])
    w = w/w.sum()
    def average(x):
        return float((w*x).sum())
    report = {}
    for i, name in enumerate(OPTIONS):
        for j, gate in enumerate(GATES):
            a = alpha[..., i, j]
            report[name+"_"+gate] = dict(mean=average(a), zero=average(a == 0), one=average(a == 1),
                sd=average((a-average(a))**2)**.5, cv_brier_vs_refit=average(delta[..., i, j]))
    return report


def summarize(data):
    batch = np.stack([record[0] for record in data])
    task = batch.mean(axis=(0, 2))
    deployments = batch.mean(axis=1)
    metrics = {key: dict(brier=float(x), hit=float(y)) for key, (x,y)
               in zip(ARMS, task.mean(axis=0), strict=True)}
    n = len(task)
    draws = np.random.default_rng(2412267).integers(0, n, size=(4000, n))
    boot = np.zeros((len(draws), n))
    np.add.at(boot, (np.arange(len(draws))[:, None], draws), 1/n)
    def comparison(a, b):
        i, j = ARMS.index(a), ARMS.index(b)
        diff = task[:, i] - task[:, j]
        loss, hit = diff.mean(axis=0)
        interval = np.quantile(boot @ diff, [.025, .975], axis=0)
        spread = deployments[:, :, i] - deployments[:, :, j]
        item = dict(brier=float(loss), hit=float(hit), brier_interval=interval[:, 0].tolist(),
                    hit_interval=interval[:, 1].tolist(), within=bool(within(diff.mean(axis=0))),
                    passes=int(within(spread).sum()),
                    brier_range=[float(spread[..., 0].min()), float(spread[..., 0].max())],
                    hit_range=[float(spread[..., 1].min()), float(spread[..., 1].max())])
        return item
    paired = {other: comparison(TARGET, other) for other in ARMS if other != TARGET}
    to_refit = {other: comparison(other, "refit") for other in GATED}
    for key in EVIDENCE:
        delta = task[:, ARMS.index(TARGET), 0] - task[:, ARMS.index(key), 0]
        paired[key]["sign"] = sign_test(delta)
    mask = np.logical_and.reduce([within(deployments[:, :, ARMS.index(TARGET)] -
                                         deployments[:, :, ARMS.index(other)]) for other in STATIC])
    return dict(metrics=metrics, paired=paired, versus_refit=to_refit, weights=weights(data),
                within=all(paired[k]["within"] for k in STATIC)), mask


def evaluate(policies, tests):
    domains, masks = {}, {}
    for d, name in enumerate(DOMAINS):
        (trials,) = zip(*tests[4*d:4*d+4], strict=True)
        records = [strata(policy, d, trials) for policy in policies]
        domains[name] = {}
        for g in records[0]:
            domains[name][g], mask = summarize([row[g] for row in records])
            masks[g] = masks.get(g, True) & mask
    summary = {g: dict(within=all(x[g]["within"] for x in domains.values()),
                       passes=int(mask.sum()), deployments=mask.size,
                       per_seed=mask.sum(axis=1).tolist()) for g, mask in masks.items()}
    return dict(domains=domains, summary=summary, receipts=[p.info for p in policies])


def evidence(cells):
    scores = [row["paired"][key] for row in cells.values() for key in EVIDENCE]
    check(len(scores) == 36, "family size")
    adjusted = holm([item["sign"]["p"] for item in scores])
    for item, adj in zip(scores, adjusted, strict=True):
        item["sign"]["adjusted"] = float(adj)
        item["evidence"] = (item["brier"] < 0 and item["brier_interval"][1] < 0 and
                            adj <= .05 and item["hit"] >= -.005)
        item["evidence"] = bool(item["evidence"])
    return {name: all(row["paired"][key]["evidence"] for key in EVIDENCE)
            for name, row in cells.items()}


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {mode: [freeze(training, mode, seed) for seed in SEEDS] for mode in REGIMES}
    del training
    tests, _ = load(repo, "score")
    results = {mode: evaluate(policies, tests) for mode, policies in fixed.items()}
    main = {f"{key}.{d}.{g}": row for key, mode in results.items()
            for d, v in mode["domains"].items() for g, row in v.items() if g in ("equal", "small")}
    price = max(r["bytes"]["ward"]["total"] for mode in results.values() for r in mode["receipts"])
    return dict(regimes=results, max_bytes=price, evidence=evidence(main),
                passes=all(v["within"] for v in main.values()) and price <= 14523,
                tasks={name: tests[4*d][0].inputs.n for d, name in enumerate(DOMAINS)})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
