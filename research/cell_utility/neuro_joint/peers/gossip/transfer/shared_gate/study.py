"""Whole-task pairing with an explicit audit of validation-derived buckets."""
import json
from pathlib import Path
import sys

import numpy as np

from ..gates.study import holm, sign_test, within
from ..policy import load
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..study import task_scores
from .train import ARMS, GATES, REGIMES, SEEDS, freeze, predict


STATIC = ("refit", "ward6", "half6")
EVIDENCE = ("refit", "random_cluster", "position", "continuous4")
EXTRA = (("exact4", "exact6"), ("ward4", "ward6"), ("continuous4", "continuous6"),
         ("weighted4", "weighted6"), ("half4", "half6"), ("length", "global"))


def score(policy, i, trials):
    pieces = []
    for t in trials:
        p = predict(policy, i, t.inputs)
        rows = task_scores(t.inputs, t.y, p.reshape(len(p), -1))
        pieces.append(rows.reshape(t.inputs.n, *p.shape[1:], 2))
    result = np.stack(pieces).mean(axis=0)
    check(np.isfinite(result).all(), "missing trial")
    return result


def strata(policy, d, trials):
    ids = receivers(d)
    table = np.stack([score(policy, i, trials) for i in ids])
    counts, heavy = policy.group.fit_trials[ids], policy.group.heavy[ids]
    groups = dict(equal=np.ones(len(ids)), trial_weighted=counts)
    if heavy.any():
        check(heavy.sum() == 1 and (counts[~heavy] == 1).all(), "skewed ownership")
        groups.update(heavy=heavy, small=~heavy)
    w = policy.weights[ids]
    return {name: (np.average(table, axis=0, weights=mass),
                   np.average(w, axis=0, weights=mass),
                   np.average(w*w, axis=0, weights=mass))
            for name, mass in groups.items()}


def summarize(items):
    batch, alpha, square = [np.stack(col) for col in zip(*items, strict=True)]
    task = batch.mean(axis=(0, 2))
    deployments = batch.mean(axis=1)
    metrics = {k: dict(brier=float(x), hit=float(y)) for k, (x,y)
               in zip(ARMS, task.mean(axis=0), strict=True)}
    n = len(task)
    ids = np.random.default_rng(2412267).integers(0, n, (4000, n))
    weights = np.zeros((len(ids), n))
    np.add.at(weights, (np.arange(len(ids))[:, None], ids), 1/n)

    def pair(a, b):
        i, j = ARMS.index(a), ARMS.index(b)
        diff = task[:, i] - task[:, j]
        ci = np.quantile(weights @ diff, [.025, .975], axis=0)
        amount = deployments[:, :, i] - deployments[:, :, j]
        row = dict(brier=float(diff[:, 0].mean()), hit=float(diff[:, 1].mean()),
                   brier_interval=ci[:,0].tolist(), hit_interval=ci[:,1].tolist(),
                   brier_range=[float(amount[..., 0].min()), float(amount[..., 0].max())],
                   hit_range=[float(amount[..., 1].min()), float(amount[..., 1].max())],
                   passes=int(within(amount).sum()), within=bool(within(diff.mean(axis=0))))
        if a == "pooled" and b in EVIDENCE:
            row["sign"] = sign_test(diff[:,0])
        return row

    mean, second = alpha.mean(axis=(0,1)), square.mean(axis=(0,1))
    summaries = {k: dict(mean=float(x), sd=float(np.sqrt(max(0., y-x*x))))
                 for k,x,y in zip(GATES,mean,second,strict=True)}
    paired = {key: pair("pooled", key) for key in ARMS if key != "pooled"}
    extra = {a+"_minus_"+b: pair(a,b) for a,b in EXTRA}
    mask = np.logical_and.reduce([within(deployments[:, :, ARMS.index("pooled")]
                                         - deployments[:, :, ARMS.index(k)]) for k in STATIC])
    return dict(metrics=metrics, paired=paired, contrasts=extra, weights=summaries,
                within=all(paired[k]["within"] for k in STATIC)), mask


def evaluate(policies, tests):
    domains, joint, proxy = {}, {}, {}
    for d, domain in enumerate(DOMAINS):
        (trials,) = zip(*tests[4*d:4*d+4], strict=True)
        rows = [strata(policy, d, trials) for policy in policies]
        domains[domain] = {}
        for g in rows[0]:
            domains[domain][g], mask = summarize([record[g] for record in rows])
            joint[g] = joint.get(g, True) & mask
        cnt = np.array([p.info["buckets"][domain] for p in policies]).sum(axis=0)
        proxy[domain] = dict(counts=cnt.tolist(), long_fraction=float(cnt[1::2].sum()/cnt.sum()))
    summary = {g: dict(within=all(x[g]["within"] for x in domains.values()),
                       passes=int(mask.sum()), deployments=mask.size, per_seed=mask.sum(axis=1).tolist())
               for g,mask in joint.items()}
    return dict(domains=domains, proxy=proxy, summary=summary, receipts=[p.info for p in policies])


def evidence(cells):
    scores = [row["paired"][key] for row in cells.values() for key in EVIDENCE]
    check(len(scores) == 36, "family")
    values = holm([row["sign"]["p"] for row in scores])
    for row, adjusted in zip(scores, values, strict=True):
        row["sign"]["adjusted"] = float(adjusted)
        row["evidence"] = bool(row["brier"] < 0 and row["brier_interval"][1] < 0 and
                               adjusted <= .05 and row["hit"] >= -.005)
    return {name: all(row["paired"][k]["evidence"] for k in EVIDENCE)
            for name, row in cells.items()}


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {mode: [freeze(training, mode, seed) for seed in SEEDS] for mode in REGIMES}
    del training
    tests, _ = load(repo, "score")
    results = {mode: evaluate(models, tests) for mode, models in fixed.items()}
    main = {f"{mode}.{d}.{g}": row for mode, v in results.items()
            for d, record in v["domains"].items() for g, row in record.items() if g in ("equal", "small")}
    price = max(r["prices"]["combined"] for mode in results.values() for r in mode["receipts"])
    return dict(regimes=results, max_bytes=price, evidence=evidence(main),
                passes=all(v["within"] for v in main.values()) and price <= 14523,
                tasks={name: tests[4*d][0].inputs.n for d, name in enumerate(DOMAINS)})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
