"""No source beyond the existing three pinned simulation archives."""
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import load
from ..projection.study import forecast, spread
from ..scaling.study import interval
from ..selector import check
from ..study import task_scores
from .experiment import ARM, EXTRA, LAYOUTS, freeze
from .partitions import DOMAINS, SCENARIOS, SEEDS, receivers


def receiver_scores(policy, i, tests):
    prior = policy.priors[:, :, i]
    layouts, count, d = prior.shape
    values = []
    for test in tests:
        p = test.inputs
        predicted = forecast(policy.models[i], p, prior.reshape(-1, d))
        refit = policy.refits[i].predict(p)[0]
        score = task_scores(p, test.y, np.column_stack((predicted, refit)))
        common = score[:, :-1].reshape(p.n, layouts, count, 2)
        own = np.broadcast_to(score[:, -1, None, None, :], (p.n, layouts, 1, 2))
        values.append(np.concatenate((common[:, :, :7], own, common[:, :, 7:]), axis=2))
    result = np.stack(values).mean(axis=0)
    check(np.isfinite(result).all(), "all trials required")
    return result


def cohort_scores(mode, policy, d, tests):
    ids = receivers(d)
    data = np.stack([receiver_scores(policy, i, tests) for i in ids])
    weights = policy.tasks[ids, 0]
    small = weights == 1
    result = dict(equal=data.mean(axis=0), task_weighted=np.average(data, axis=0, weights=weights))
    if mode == "skew":
        check(small.sum() == 12 and np.all(policy.tasks[ids, 1][small] == 1), "small ownership")
        result.update(small=data[small].mean(axis=0), heavy=data[~small].mean(axis=0))
    return result


def summarize(batch, names):
    # assignment, held task, tree layout, policy, metric
    check(batch.ndim == 5 and batch.shape[2:] == (LAYOUTS, len(names), 2), "dimensions")
    per_task = batch.mean(axis=(0, 2))
    deployments = batch.mean(axis=1)
    aggregate = per_task.mean(axis=0)
    modes = {name: dict(brier=float(x), hit=float(y))
             for name, (x, y) in zip(names, aggregate, strict=True)}
    comparisons = {name: interval(per_task[:, 1] - per_task[:, j])
                   for j, name in enumerate(names) if j != 1}
    delta = deployments[:, :, 1] - deployments[:, :, 0]
    loss, hits = delta.mean(axis=(0, 1))
    passed = (delta[:, :, 0] <= .001) & (delta[:, :, 1] >= -.005)
    # Descriptive total variance decomposition. No independence assumption.
    explained = delta.mean(axis=1).var(axis=0)
    within = delta.var(axis=1).mean(axis=0)
    check(np.max(np.abs(explained+within-delta.var(axis=(0, 1)))) < 1e-14, "variance identity")
    sensitivity = dict(
        brier_deltas=spread(delta[:, :, 0]), hit_deltas=spread(delta[:, :, 1]),
        assignment_sd=np.sqrt(explained).tolist(), mean_square_layout_sd=np.sqrt(within).tolist(),
        canonical=interval((batch[:, :, 0, 1] - batch[:, :, 0, 0]).mean(axis=0)),
        per_assignment_passes=passed.sum(axis=1).tolist(),
        passes=int(passed.sum()), deployed=passed.size,
        within=bool(loss <= .001 and hits >= -.005))
    return dict(metrics=modes, paired=comparisons, sensitivity=sensitivity), passed


def evaluate(mode, policies, tests):
    names = (*ARM, *EXTRA) if mode == "repeat" else ARM
    domains, joint = {}, {}
    for d, domain in enumerate(DOMAINS):
        (bundle,) = zip(*tests[d*4:d*4+4], strict=True)
        per_seed = [cohort_scores(mode, policy, d, bundle) for policy in policies]
        rows = {}
        for key in per_seed[0]:
            batch = np.stack([data[key] for data in per_seed])
            rows[key], passed = summarize(batch, names)
            joint[key] = joint.get(key, True) & passed
        domains[domain] = rows
    reports = {}
    for key, passed in joint.items():
        reports[key] = dict(through_all=int(passed.sum()), out_of=passed.size,
                            every_layout_assignments=int(passed.all(axis=1).sum()),
                            canonical=int(passed[:, 0].sum()),
                            passes=all(item[key]["sensitivity"]["within"] for item in domains.values()))
    return dict(domains=domains, summary=reports, assignments=[p.info for p in policies])


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {mode: [freeze(training, mode, seed, live=seed == SEEDS[0]) for seed in SEEDS]
             for mode in SCENARIOS}
    fixed["repeat"] = [freeze(training, "repeat", SEEDS[0])]
    del training
    tests, _ = load(repo, "score")
    results = {mode: evaluate(mode, policies, tests) for mode, policies in fixed.items()}
    costs = [price["total"] for mode in SCENARIOS for policy in fixed[mode]
             for price in policy.info["prices"]]
    return dict(scenarios=results, maximum_bytes=max(costs), minimum_bytes=min(costs),
                tasks={name: tests[d*4][0].inputs.n for d, name in enumerate(DOMAINS)},
                passes=all(results[m]["summary"]["equal"]["passes"] for m in SCENARIOS)
                       and max(costs) <= 14850)


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
