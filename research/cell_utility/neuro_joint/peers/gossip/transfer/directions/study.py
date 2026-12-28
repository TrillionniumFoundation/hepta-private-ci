"""Topology sensitivity, exact pooled controls and matched-cost clustering."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ..compact.fields import D, N, SLOTS, narrow
from ..compact.protocols import priors
from ..policy import PINS, fit as direct_fit, load
from ..projection.study import forecast, spread
from ..scaling.optimize import full
from ..scaling.study import interval, prepare
from ..selector import N as TRIALS, check
from ..study import task_scores
from .local import candidates, fit, readout
from .pipes import execute
from .reduce import DOWN, GROUPS, LIVE, METHODS, SEEDS, UP, pooled, slots
from .wire import replay


CLUSTERED = (*METHODS, "random")
RADIUS = 3/(2*UP) + 1/(2*DOWN)


def cluster(rule, seed, rotation, p, counts, local, reference, log):
    order = np.roll(np.arange(N), -rotation)
    table, assignment, bill = replay(p[order], counts[order], rule, seed)
    groups = np.empty_like(assignment)
    groups[order] = assignment
    sums = np.zeros((GROUPS, D))
    np.add.at(sums, groups, p)
    check(np.array_equal(np.bincount(groups, minlength=GROUPS), table.counts), "wrong roster")
    error = float(np.max(np.abs(table.values / DOWN - sums / table.counts[:, None])))
    check(error <= RADIUS+1e-12, "centroid rounding")
    log["centroid_error"].append(error)
    log["largest"].append(int(table.counts.max()))
    realized, diagnostic = [], []
    for i, item in enumerate(local):
        m, mu = candidates(item, groups[i], table)
        member = np.arange(GROUPS) == groups[i]
        other = table.counts - member
        remaining = sums - member[:, None]*item[0]
        exact = remaining[other > 0] / m[:, None]
        radius = (RADIUS * table.counts[other > 0] + member[other > 0]/(2*UP)) / m
        discrepancy = np.max(np.abs(mu - exact), axis=1)
        check((discrepancy <= radius+1e-12).all(), "self removal rounding")
        a = fit(item, m, mu)
        b = fit(item, m, exact)
        check(reference[i].value - b.value >= -1e-9, "restriction exceeds full")
        log["gap"].append(max(a.gap, b.gap))
        log["iterations"].append(max(a.steps, b.steps))
        log["peer_error"].append(float(discrepancy.max()))
        log["restriction_loss"].append(reference[i].value - b.value)
        log["rounding_loss"].append(b.value - a.value)
        realized.append(a.prior)
        diagnostic.append(b.prior)
    return np.stack(realized), np.stack(diagnostic), groups, bill


def freeze(cohort, training):
    local = list(map(narrow, cohort.local))
    p = np.stack([x[0] for x in local])
    counts = np.stack([slots(model) for model in cohort.models])
    reference = full(local)
    policies = {"full": priors(reference)[None, :, :]}
    audits, live = {}, {}
    for rule in (*CLUSTERED, "fallback"):
        records = defaultdict(list)
        deployment = [(seed, 0) for seed in SEEDS] if rule == "random" else [
            (0, offset) for offset in (range(N) if rule in METHODS else (0,))]
        results = [cluster(rule, seed, offset, p, counts, local, reference, records)
                   for seed, offset in deployment]
        paid, ideal, groups, bills = zip(*results, strict=True)
        check(all(b == bills[0] for b in bills), "deployment price changed")
        live[rule] = paid[0][:, None, :], bills[0], groups[0]
        if rule != "fallback":
            policies[rule] = np.stack(paid)
            policies[rule+"_ideal"] = np.stack(ideal)
            audits[rule] = {key: spread(value) for key, value in records.items()}
    check(np.array_equal(live["axis"][0], live["fallback"][0]) and
          np.array_equal(live["axis"][2], live["fallback"][2]), "wide disagreement")
    table, _, bill = replay(p, counts, "pool", 0)
    check(np.array_equal(table.values, counts.sum(axis=0)), "lost fit counts")
    original = direct_fit(*(pair[0] for pair in training))
    check(np.array_equal(original.prior[SLOTS], pooled(table.values)), "pooled reconstruction")
    pool_results = np.stack([readout(item, counts[i], None, table) for i, item in enumerate(local)])
    live["pool"] = pool_results, bill, np.full(N, 255)
    for k, name in enumerate(("pool", "peer_pool")):
        policies[name] = pool_results[None, :, k, :]
    ready = [live[mode] for mode, _ in LIVE]
    expected, budgets, ids = zip(*ready, strict=True)
    check(all(live[mode][1] == live["axis"][1] for mode in CLUSTERED), "cost mismatch")
    ipc = execute(cohort.packets, counts, expected, budgets, ids)
    info = dict(audit=audits, pipe=ipc, budgets={key: x[1] for key, x in live.items()},
                canonical_sizes={k: np.bincount(live[k][2]).tolist() for k in CLUSTERED},
                pooled_actions=int(table.values[0].sum()), pooled_exact=True)
    return policies, info


def outcomes(score, direct, random):
    average = score.mean(axis=1)
    deployments = score.mean(axis=0)
    delta = deployments - direct.mean(axis=0)
    passes = (delta[:, 0] <= .001) & (delta[:, 1] >= -.005)
    info = dict(brier=spread(deployments[:, 0]), hit=spread(deployments[:, 1]),
                vs_full=interval(average - direct), vs_random=interval(average - random),
                count_in_tolerance=int(passes.sum()),
                within=bool(delta[:, 0].mean() <= .001 and delta[:, 1].mean() >= -.005))
    return info, passes


def evaluate(policies, models, tests, earlier):
    table = np.concatenate(list(policies.values()))
    slices = {}
    offset = 0
    for key, values in policies.items():
        slices[key] = slice(offset, offset + len(values))
        offset += len(values)
    domains, all_pass = {}, {}
    for d, domain in enumerate(PINS):
        trials = []
        for j in range(d * 4, d * 4 + 4):
            (test,) = tests[j]
            group = [task_scores(test.inputs, test.y, forecast(models[i], test.inputs, table[:, i]))
                     for i in range(j, N, TRIALS)]
            trials.append(np.stack(group).mean(axis=0))
        scores = np.stack(trials).mean(axis=0)
        check(np.isfinite(scores).all(), "empty score")
        direct = scores[:, slices["full"].start]
        random = scores[:, slices["random"]].mean(axis=1)
        old = earlier["scores"]["all92"][domain]["metrics"]
        check(np.max(np.abs(direct.mean(axis=0) -
                            [old["direct"]["brier"], old["direct"]["hit"]])) < 1e-10,
              "direct control")
        reference = {k: old[k] for k in ("direct", "solo", "refit", "central8", "central16")}
        arms = {}
        for key in (*CLUSTERED, "pool", "peer_pool"):
            panel = scores[:, slices[key]]
            row, passes = outcomes(panel, direct, random)
            all_pass[key] = all_pass.get(key, True) & passes
            if key in CLUSTERED:
                exact = scores[:, slices[key+"_ideal"]]
                row["unrounded"] = exact.mean(axis=(0, 1)).tolist()
                row["vs_unrounded"] = interval((panel - exact).mean(axis=1))
            if key in METHODS:
                row["canonical"] = outcomes(panel[:, :1], direct, random)[0]
            arms[key] = row
        domains[domain] = dict(tasks=len(scores), reference=reference, arms=arms)
    return domains, {k: int(v.sum()) for k, v in all_pass.items()}


def run(repo):
    training, _ = load(repo, "fit")
    cohort = prepare(training, 4, 4, 1)
    policies, metadata = freeze(cohort, training)
    del training
    previous = json.loads(Path(__file__).parents[1].joinpath("compact/results.json").read_text())
    tests, _ = load(repo, "score")
    domains, passes = evaluate(policies, cohort.models, tests, previous)
    primary = [d["arms"]["axis"] for d in domains.values()]
    passed = all(x["within"] and x["canonical"]["within"] for x in primary)
    return dict(**metadata, domains=domains, deployments_passing_every_domain=passes,
                passes=passed and metadata["budgets"]["axis"]["total"] <= 14850)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2, sort_keys=True, allow_nan=False))
