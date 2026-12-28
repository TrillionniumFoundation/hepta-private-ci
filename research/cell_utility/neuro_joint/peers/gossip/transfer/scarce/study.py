"""Exploratory scarce-validation stress on previously scored simulations."""
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import load
from ..projection.study import forecast
from ..robust.partitions import DOMAINS, receivers
from ..robust.study import summarize
from ..selector import check
from ..study import task_scores
from .experiment import ARMS, freeze, switches
from .ownership import REGIMES, SEEDS


def receiver(policy, i, bundle):
    priors = policy.priors[:, :, i]
    group = policy.group
    trials = []
    for test in bundle:
        p = test.inputs
        predictions = forecast(group.models[i], p, priors.reshape(-1, priors.shape[-1]))
        values = switches(predictions.reshape(len(test.y), *priors.shape[:2]),
                          group.refits[i].predict(p)[0], group.validation_tasks[i])
        check(np.all((values >= -1e-10) & (values <= 1+1e-10)), "probability range")
        score = task_scores(p, test.y, values.reshape(len(test.y), -1))
        trials.append(score.reshape(p.n, values.shape[1], len(ARMS), 2))
    mean = np.stack(trials).mean(axis=0)
    check(np.isfinite(mean).all(), "empty task")
    return mean


def panels(mode, policy, d, bundle):
    ids = receivers(d)
    data = np.stack([receiver(policy, i, bundle) for i in ids])
    weights = policy.group.fit_trials[ids]
    v = policy.group.validation_tasks[ids]
    heavy = policy.group.heavy[ids]
    result = dict(equal=data.mean(axis=0),
                  trial_weighted=np.average(data, axis=0, weights=weights))
    if mode != "balanced":
        check(heavy.sum() == 1 and (weights[~heavy] == 1).all(), "concentrated fit")
        result["heavy"] = data[heavy].mean(axis=0)
        result["small"] = data[~heavy].mean(axis=0)
    if (v == 1).any():
        result["single"] = data[v == 1].mean(axis=0)
    if (v == 0).any():
        check((v == 0).sum() == 8 and (v == 1).sum() == 7, "missing validation count")
        result["active"] = data[v > 0].mean(axis=0)
        result["missing"] = data[v == 0].mean(axis=0)
    return result


def evaluate(mode, policies, tests):
    domains, passed = {}, {}
    for d, domain in enumerate(DOMAINS):
        (bundle,) = zip(*tests[d*4:d*4+4], strict=True)
        per_seed = [panels(mode, policy, d, bundle) for policy in policies]
        report = {}
        for name in per_seed[0]:
            batch = np.stack([data[name] for data in per_seed])
            stats, passes = summarize(batch, ARMS)
            passed[name] = passed.get(name, True) & passes
            report[name] = stats
        domains[domain] = report
    summary = {key: dict(within=all(x[key]["sensitivity"]["within"] for x in domains.values()),
                        passes=int(result.sum()), deployments=result.size)
               for key, result in passed.items()}
    return dict(domains=domains, summary=summary, assignments=[x.info for x in policies])


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {mode: [freeze(training, mode, seed) for seed in SEEDS] for mode in REGIMES}
    # Only the validation assignment changes between the concentrated runs.
    for j in range(len(SEEDS)):
        original = fixed["fit_skew"][j]
        for key in ("both", "missing"):
            other = fixed[key][j]
            check(np.array_equal(original.priors[:, 6], other.priors[:, 6]) and
                  all(x.counts == y.counts and x.positive == y.positive for x, y in
                      zip(original.group.models, other.group.models, strict=True)), "fit changed")
    del training
    tests, _ = load(repo, "score")
    results = {key: evaluate(key, policies, tests) for key, policies in fixed.items()}
    prices = [bill["total"] for data in fixed.values() for policy in data for bill in policy.info["prices"]]
    passes = all(row["summary"]["equal"]["within"] for row in results.values())
    passes = passes and results["missing"]["summary"]["active"]["within"]
    return dict(regimes=results, passes=passes and max(prices) <= 14850,
                minimum_bytes=min(prices), maximum_bytes=max(prices),
                tasks={key: tests[i*4][0].inputs.n for i, key in enumerate(DOMAINS)})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
