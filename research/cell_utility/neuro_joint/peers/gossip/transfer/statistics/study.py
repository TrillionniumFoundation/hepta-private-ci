"""Same 93 previously exposed tasks, no expansion of the independent sample."""
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import load
from ..projection.study import forecast
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..study import task_scores
from .estimators import (ARMS, BASIC, BLIND, LAYOUTS, REGIMES, SEEDS, freeze)
from .examples import examples


SPEC = dict(blind=("cal_equal", ("solo", "cal_nearest")),
            informed=("mixed", ("full", "ward")))
CONTRASTS = (("ward", "random"), ("ward", "refit"), ("full", "refit"),
             ("cal_nearest", "cal_tree_mean"), ("slot_equal", "slot_local"),
             ("blend_mixed", "blend_ward"), ("blend_mixed", "blend_full"))


def predict(policy, i, inputs):
    bank = policy.priors[i]
    p = forecast(policy.group.models[i], inputs, bank.reshape(-1, bank.shape[-1]))
    raw = p.reshape(len(p), LAYOUTS, len(BASIC))
    refit = policy.group.refits[i].predict(inputs)[0]
    solo = np.broadcast_to(refit[:, None], raw.shape[:2])
    blends = [(raw[:, :, BASIC.index(key)] + solo)/2 for key in ("mixed", "full", "ward")]
    result = np.concatenate((raw, np.stack((solo, *blends), axis=2)), axis=2)
    check(result.shape == (len(inputs.raw), LAYOUTS, len(ARMS)) and
          np.all((result >= -1e-10) & (result <= 1+1e-10)), "bad forecast")
    return result


def receiver(policy, i, bundle):
    trials = []
    for test in bundle:
        values = predict(policy, i, test.inputs)
        score = task_scores(test.inputs, test.y, values.reshape(len(test.y), -1))
        trials.append(score.reshape(test.inputs.n, LAYOUTS, len(ARMS), 2))
    mean = np.stack(trials).mean(axis=0)
    check(np.isfinite(mean).all(), "empty score trial")
    return mean


def panels(policy, d, bundle):
    ids = receivers(d)
    data = np.stack([receiver(policy, i, bundle) for i in ids])
    mass, heavy = policy.group.fit_trials[ids], policy.group.heavy[ids]
    result = dict(equal=data.mean(axis=0),
                  trial_weighted=np.average(data, axis=0, weights=mass))
    if heavy.any():
        check(heavy.sum() == 1 and (mass[~heavy] == 1).all(), "heavy allocation")
        result["small"] = data[~heavy].mean(axis=0)
        result["heavy"] = data[heavy].mean(axis=0)
    return result


def within(diff):
    return (diff[..., 0] <= .001) & (diff[..., 1] >= -.005)


def summary(batch):
    # seed, task, layout, estimate, loss and hit.
    tasks = batch.mean(axis=(0, 2))
    mean = tasks.mean(axis=0)
    deployments = batch.mean(axis=1)
    n = len(tasks)
    indexes = np.random.default_rng(2412267).integers(0, n, size=(4000, n))
    weights = np.zeros((len(indexes), n), dtype=float)
    np.add.at(weights, (np.arange(len(indexes))[:, None], indexes), 1/n)
    stats = {key: dict(brier=float(x), hit=float(y)) for key, (x, y) in zip(ARMS, mean, strict=True)}
    def pair(key, other):
        i, j = ARMS.index(key), ARMS.index(other)
        values = tasks[:, i] - tasks[:, j]
        ci = np.quantile(weights @ values, [.025, .975], axis=0)
        diff = deployments[:, :, i] - deployments[:, :, j]
        loss, hit = values.mean(axis=0)
        return dict(brier=float(loss), hit=float(hit),
                    brier_interval=ci[:, 0].tolist(), hit_interval=ci[:, 1].tolist(),
                    passes=int(within(diff).sum()), within=bool(within(values.mean(axis=0))),
                    brier_range=[float(diff[..., 0].min()), float(diff[..., 0].max())],
                    hit_range=[float(diff[..., 1].min()), float(diff[..., 1].max())])

    contrasts = {a+"_minus_"+b: pair(a, b) for a, b in CONTRASTS}
    passes, paired = {}, {}
    for section, (key, baseline) in SPEC.items():
        controls = BLIND if section == "blind" else ARMS
        paired[key] = {other: pair(key, other) for other in controls if key != other}
        passes[section] = np.logical_and.reduce([
            within(deployments[:, :, ARMS.index(key)] - deployments[:, :, ARMS.index(other)])
            for other in baseline])
    return dict(metrics=stats, paired=paired, contrasts=contrasts), passes


def evaluate(policies, tests):
    domains, joint = {}, {}
    for d, domain in enumerate(DOMAINS):
        (bundle,) = zip(*tests[4*d:4*d+4], strict=True)
        runs = [panels(policy, d, bundle) for policy in policies]
        domains[domain] = {}
        for group in runs[0]:
            data, passed = summary(np.stack([row[group] for row in runs]))
            domains[domain][group] = data
            for key, mask in passed.items():
                joint.setdefault(group, {})
                joint[group][key] = joint[group].get(key, True) & mask
    verdict = {}
    for group, pass_masks in joint.items():
        verdict[group] = {}
        for section, (key, baseline) in SPEC.items():
            mask = pass_masks[section]
            ok = all(row[group]["paired"][key][control]["within"]
                     for row in domains.values() for control in baseline)
            verdict[group][section] = dict(within=ok, deployments=mask.size, passes=int(mask.sum()))
    return dict(domains=domains, verdict=verdict, audits=[policy.info for policy in policies])


def run(repo):
    training, _ = load(repo, "fit")
    fixed = {key: [freeze(training, key, seed) for seed in SEEDS] for key in REGIMES}
    del training
    tests, _ = load(repo, "score")
    result = {key: evaluate(policies, tests) for key, policies in fixed.items()}
    by_section = dict(blind="equal", informed="joint")
    max_bytes = {key: max(r["bytes"][protocol]["total"] for v in result.values() for r in v["audits"])
                 for key, protocol in by_section.items()}
    passes = {key: max_bytes[key] <= 14523 and
              all(group[key]["within"] for v in result.values()
                  for name, group in v["verdict"].items() if name in ("equal", "small"))
              for key in SPEC}
    return dict(regimes=result, maximum_bytes=max_bytes, passes=passes, examples=examples(),
                tasks={d: tests[i*4][0].inputs.n for i, d in enumerate(DOMAINS)})


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), sort_keys=True, indent=2, allow_nan=False))
