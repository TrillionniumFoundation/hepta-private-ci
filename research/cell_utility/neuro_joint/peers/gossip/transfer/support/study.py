"""Conditional transport, same-precision direct comparison and two seed blocks."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ..compact.fields import INDEX, N, narrow
from ..compact.protocols import priors
from ..overlap import schema as low
from ..overlap.solve import basis, fit
from ..policy import PINS, load
from ..projection.study import forecast, spread
from ..scaling.optimize import full
from ..scaling.study import interval, prepare, shard
from ..selector import N as TRIALS, check
from ..study import task_scores
from .pipes import execute
from .protocol import (BLOCKS, DRAWS, FAULTS, OMIT, R, RULES, SCHEDULE, assign,
                       contribution, design, eligible, replay, support, synthetic,
                       without_self)


def coverage(panels):
    bins = np.concatenate([x.inputs.bins for x in panels])
    slots = INDEX[bins]
    check((slots >= 0).all(), "unreachable input")
    return dict(rows=len(slots), distinct=len(np.unique(slots)),
                outside_rows=int(OMIT[slots].sum()), outside_slots=int(len(np.unique(slots[OMIT[slots]]))))


def witnesses(training, models):
    masks = []
    for r in range(4):
        for train, _ in training:
            local = shard(train, 4, r)
            mask = support(local.inputs.bins)
            model = models[len(masks)]
            rebuilt = np.array([32*x[0] + 16*x[11] + 8*x[2] + 4*x[3] + 2*x[4] + x[5]
                                for x in model.counts])
            check(support(rebuilt) == mask and sum(model.counts.values()) == len(local.y),
                  "witness disagrees with local counts")
            masks.append(mask)
    return tuple(masks)


def trial(local, masks, step, log):
    rule, seed, case = SCHEDULE[step]
    if case:
        local, masks = zip(*(synthetic(i, case) for i in range(N)), strict=True)
    p = np.stack([item[0] for item in local])
    labels = np.array([assign(rule, R, seed, i, row) for i, row in enumerate(p)])
    table, budget = replay(p, masks, labels, step)
    all_slots, wide_budget = replay(p, masks, labels, step, force=True)
    check(np.array_equal(table.values, all_slots.values) and
          np.array_equal(table.counts, all_slots.counts), "full-width witness disagreement")
    # Reuse the prior fixed six-membership, four-bit codec as an independent
    # fresh stream. Its step 3 carries the same precision for any assignment.
    coarse, coarse_sum = low.replay(p, labels, 3)
    codes = design(R)[labels]
    total = codes.T @ p
    high, simple, exact = [], [], []
    for i, item in enumerate(local):
        own = contribution(item[0], masks[i], labels[i])
        hist, moments = without_self(own, table)
        same_hist, same_moments = without_self(own, all_slots)
        coarse_hist, coarse_moments = low.without_self(
            low.contribution(item[0], R, labels[i]), (coarse, coarse_sum), R)
        check(np.array_equal(hist, same_hist) and np.array_equal(hist, coarse_hist) and
              np.array_equal(moments, same_moments), "changed reduced input")
        z = basis(R, hist)
        refined = fit(item, z, moments)[0]
        baseline = fit(item, z, coarse_moments)[0]
        ideal = fit(item, z, total - codes[i, :, None] * item[0])[0]
        high.append(refined.prior)
        simple.append(baseline.prior)
        exact.append(ideal.prior)
        other = np.arange(N) != i
        for name, result in (("conditional", refined), ("four", baseline), ("exact", ideal)):
            applied = item[0] + result.weights[labels[other]] @ (p[other] - item[0])
            log[name + "_reconstruction"].append(float(np.max(np.abs(result.raw - applied))))
            log[name + "_loss"].append(ideal.value - result.value)
            log[name + "_clipped"].append(result.clipped)
            log["gap"].append(result.gap)
            log["violation"].append(max(result.negative, result.mass-1))
    return np.stack((high, simple, exact)), budget, wide_budget


def score(frozen, models, tests, earlier, prior):
    report = {}
    for d, domain in enumerate(PINS):
        trials = []
        for j in range(4*d, 4*d+4):
            (test,) = tests[j]
            shards = [task_scores(test.inputs, test.y, forecast(models[i], test.inputs, frozen[:, i]))
                      for i in range(j, N, TRIALS)]
            trials.append(np.stack(shards).mean(axis=0))
        values = np.stack(trials).mean(axis=0)
        check(np.isfinite(values).all(), "empty score")
        direct = values[:, -1]
        outputs = values[:, :-1].reshape(len(values), len(DRAWS), 3, 2)
        ref = earlier["scores"]["all92"][domain]["metrics"]
        check(np.allclose(direct.mean(axis=0), [ref["direct"]["brier"], ref["direct"]["hit"]],
                          rtol=0, atol=1e-10), "changed direct control")
        item = {k: ref[k] for k in ("direct", "solo", "refit", "central8", "central16")}
        for block, seeds in BLOCKS.items():
            def choose(rule):
                return [i for i, (name, seed, _) in enumerate(DRAWS) if name == rule and seed in seeds]
            random = outputs[:, choose("iid"), 0].mean(axis=1)
            block_info = {}
            for rule in RULES:
                selected = outputs[:, choose(rule)]
                means = selected.mean(axis=1)
                modes = {}
                for channel, name in enumerate(("conditional", "four", "exact")):
                    seed_means = selected[:, :, channel].mean(axis=0)
                    delta = interval(means[:, channel] - direct)
                    modes[name] = dict(brier=spread(seed_means[:, 0]), hit=spread(seed_means[:, 1]),
                                       vs_full=delta,
                                       within=delta["brier_delta"] <= .001 and delta["hit_delta"] >= -.005)
                modes["vs_random"] = interval(means[:, 0] - random)
                modes["vs_four"] = interval(means[:, 0] - means[:, 1])
                modes["vs_exact"] = interval(means[:, 0] - means[:, 2])
                block_info[rule] = modes
                if block == "previous":
                    old = prior["domains"][domain]["methods"][rule+"6_convex"]
                    for key in ("brier", "hit"):
                        check(abs(modes["four"][key]["mean"] - old[key]["mean"]) < 1e-10 and
                              abs(modes["exact"][key]["mean"] - old["unrounded"][key]) < 1e-10,
                              "prior precision controls")
            item[block] = block_info
        report[domain] = item
    return report


def run(repo):
    training, _ = load(repo, "fit")
    cohort = prepare(training, 4, 4, 1)
    local = [narrow(item) for item in cohort.local]
    masks = witnesses(training, cohort.models)
    stage = dict(fit=coverage([x for x, _ in training]), validation=coverage([x for _, x in training]))
    eligible_count = sum(eligible(item[0], w) for item, w in zip(local, masks, strict=True))
    check(len(local) == N, "endpoint count")
    direct = priors(full(local))
    logs = defaultdict(lambda: defaultdict(list))
    runs = [trial(local, masks, i, logs[case or rule]) for i, (rule, seed, case) in enumerate(SCHEDULE)]
    predictions, budgets, wide_budgets = zip(*runs, strict=True)
    check(all(k == budgets[0] for k in budgets[:len(DRAWS)]) and
          all(k == wide_budgets[0] for k in wide_budgets), "support billing")
    ipc = execute(cohort.packets, masks, [x[0] for x in predictions], budgets)
    frozen = np.concatenate((*predictions[:len(DRAWS)], direct[None, :, :]))
    del training
    earlier = json.loads(Path(__file__).parents[1].joinpath("compact/results.json").read_bytes())
    prior = json.loads(Path(__file__).parents[1].joinpath("overlap/results.json").read_bytes())
    tests, _ = load(repo, "score")
    stage["score"] = coverage([x for (x,) in tests])
    domains = score(frozen, cohort.models, tests, earlier, prior)
    passes = {name: budgets[0]["total"] <= 14850 and
              all(v[name]["plain"]["conditional"]["within"] for v in domains.values())
              for name in BLOCKS}
    return dict(coverage=stage, eligible=eligible_count, passes=passes,
                charges=dict(conditional=budgets[0], wide=wide_budgets[0],
                             four=low.charges(R)[1], synthetic=dict(zip(FAULTS, budgets[len(DRAWS):]))),
                pipe=ipc, domains=domains,
                audit={name: {metric: spread(data) for metric, data in log.items()}
                       for name, log in logs.items()})


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
