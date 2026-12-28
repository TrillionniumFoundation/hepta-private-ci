"""One-pass public simulation. Archive labels are never inputs to grouping."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

from ..compact.fields import D, N, narrow
from ..compact.protocols import priors
from ..policy import PINS, load
from ..projection import assignment as hard
from ..projection.equal import replay as hard_replay
from ..projection.study import forecast, spread
from ..scaling.optimize import fit_weights, full
from ..scaling.study import interval, prepare
from ..selector import N as TRIALS, RIDGE, check
from ..study import task_scores
from .pipes import execute
from .schema import (RULES, SCHEDULE, SEEDS, SETTINGS, assign, charges, contribution,
                     design, replay, without_self)
from .solve import basis, fit


def previous(local, p, seed):
    group = np.array([hard.assign("folded", seed, i, row) for i, row in enumerate(p)])
    table, _ = hard_replay(p, group, hard.SCHEDULE.index(("folded", seed)))
    return priors([fit_weights(item, *hard.neighbors(hard.own_row(item[0], label), table))
                   for item, label in zip(local, group, strict=True)])


def objective(item, raw, a):
    p, u, b = item
    v = raw - p
    return float(2 * u @ v - b @ (v*v) - RIDGE * (a @ a))


def audit(item, i, labels, p, z, moment_error, paid, exact, reference):
    h = z.hist
    peers = np.arange(N) != i
    d = p[peers] - item[0]
    pattern = labels[peers]
    error = 0.
    for result in exact:
        a = result.weights[pattern]
        raw = item[0] + a @ d
        error = max(error, float(np.max(np.abs(raw - result.raw))),
                    abs(objective(item, np.clip(raw, 0., 1.), a) - result.value))
    check(error < 1e-10, "exact moments vs direct expansion")
    yes, no = paid
    base, free = exact
    check(base.value <= reference.value + 1e-9 and base.clipped == 0, "exact convex subset")
    # With the same coefficients, quantify how far the actual readout moves
    # away from a convex combination of the original uncompressed priors.
    a = yes.weights[pattern]
    raw_gap = float(np.max(np.abs(item[0] + a @ d - yes.raw)))
    bound = np.linalg.norm(a) * np.linalg.norm(z.inverse, 2) * np.linalg.norm(moment_error)
    check(raw_gap <= bound + 1e-10, "moment error bound")
    # Compare the relaxed (unclipped) objective in the same feature space.
    unrestricted = objective(item, no.raw, no.weights[pattern])
    restricted = objective(item, yes.raw, a)
    check(unrestricted >= restricted - 1e-10, "signed relaxation")
    return dict(rank=z.u.shape[1], patterns=len(h), condition=z.condition,
                moment_expansion_error=error, convex_reconstruction_error=raw_gap,
                upper_bound=float(bound), max_gap=max(yes.gap, base.gap),
                steps=max(yes.iterations, base.iterations),
                max_constraint_error=max(yes.negative, yes.mass-1, base.negative, base.mass-1),
                restriction_loss=reference.value-base.value, quantization_loss=base.value-yes.value,
                signed_gain_raw=unrestricted-restricted, signed_gain_clipped=no.value-yes.value,
                signed_quantization_loss=free.value-no.value,
                signed_negative_mass=no.negative, has_negative=int(no.negative > 1e-10),
                mass_outside=int(no.mass < -1e-10 or no.mass > 1 + 1e-10),
                signed_clipped_fraction=no.clipped/D, convex_clipped_fraction=yes.clipped/D)


def trial(local, p, reference, step, audit_log):
    rule, r, seed = SCHEDULE[step]
    labels = np.array([assign(rule, r, seed, i, row) for i, row in enumerate(p)])
    table = replay(p, labels, step)
    codes = design(r)[labels]
    total = codes.T @ p
    output, oracle = [], []
    for i, item in enumerate(local):
        hist, moments = without_self(contribution(item[0], r, labels[i]), table, r)
        z = basis(r, hist)
        unrounded = total - codes[i, :, None] * item[0]
        paid = fit(item, z, moments)
        exact = fit(item, z, unrounded)
        report = audit(item, i, labels, p, z, moments - unrounded, paid, exact, reference[i])
        for key, value in report.items():
            audit_log[key].append(value)
        output.append(priors(paid))
        oracle.append(priors(exact))
    return np.stack(output), np.stack(oracle)


def compare(metrics, control):
    difference = interval(metrics-control)
    difference["beats"] = bool(difference["brier_interval"][1] < 0 and difference["hit_delta"] >= 0)
    return difference


def evaluate(frozen, models, tests, controls, last):
    result = {}
    for domain_index, name in enumerate(PINS):
        trials = []
        for j in range(domain_index*4, domain_index*4+4):
            (test,) = tests[j]
            shards = [task_scores(test.inputs, test.y, forecast(models[i], test.inputs, frozen[:, i]))
                      for i in range(j, N, TRIALS)]
            trials.append(np.stack(shards).mean(axis=0))
        metric = np.stack(trials).mean(axis=0)
        check(np.isfinite(metric).all(), "score task")
        full_score = metric[:, -1]
        folded = metric[:, -1-len(SEEDS):-1].mean(axis=1)
        arms = metric[:, :-1-len(SEEDS)].reshape(len(metric), 2, len(SCHEDULE), 2, 2)
        paid, diagnostic = arms[:, 0], arms[:, 1]
        old = controls["scores"]["all92"][name]["metrics"]
        before = last["domains"][name]["methods"]["folded"]
        check(abs(float(full_score[:, 0].mean()) - old["direct"]["brier"]) < 1e-10 and
              abs(float(full_score[:, 1].mean()) - old["direct"]["hit"]) < 1e-10 and
              abs(float(folded[:, 0].mean()) - before["brier"]["mean"]) < 1e-10 and
              abs(float(folded[:, 1].mean()) - before["hit"]["mean"]) < 1e-10, "prior controls")
        methods = {}
        for r in SETTINGS:
            def indices(key):
                return [i for i, (rule, k, _) in enumerate(SCHEDULE) if k == r and rule == key]
            random = paid[:, indices("iid")].mean(axis=1)
            for rule in RULES:
                selected = indices(rule)
                for channel, arm in enumerate(("convex", "signed")):
                    per_seed = paid[:, selected, channel]
                    seed_means = per_seed.mean(axis=0)
                    average = per_seed.mean(axis=1)
                    ideal = diagnostic[:, selected, channel].mean(axis=(0, 1))
                    direct = compare(average, full_score)
                    within = direct["brier_delta"] <= .001 and direct["hit_delta"] >= -.005
                    methods[f"{rule}{r}_{arm}"] = dict(
                        brier=spread(seed_means[:, 0]), hit=spread(seed_means[:, 1]),
                        vs_full=direct, vs_random=compare(average, random[:, channel]),
                        vs_hard=compare(average, folded), within=within,
                        unrounded=dict(brier=float(ideal[0]), hit=float(ideal[1])))
        result[name] = dict(tasks=len(metric), methods=methods,
                            reference={k: old[k] for k in ("solo", "refit", "central8",
                                                           "central16", "direct")},
                            hard_folded=folded.mean(axis=0).tolist())
    return result


def run(repo):
    training, _ = load(repo, "fit")
    cohort = prepare(training, 4, 4, 1)
    local = [narrow(item) for item in cohort.local]
    reference = full(local)
    p = np.stack([x[0] for x in local])
    log = defaultdict(lambda: defaultdict(list))
    outputs = [trial(local, p, reference, i, log[f"{rule}{r}"])
               for i, (rule, r, seed) in enumerate(SCHEDULE)]
    paid, oracle = zip(*outputs, strict=True)
    ipc = execute(cohort.packets, paid)
    hard_priors = [previous(local, p, seed) for seed in SEEDS]
    # Move the convex/signed channel next to the trial index for task_scores.
    all_results = np.stack((paid, oracle)).transpose(0, 1, 3, 2, 4).reshape(-1, N, D)
    frozen = np.concatenate((all_results, np.stack(hard_priors), priors(reference)[None, :, :]))
    del training
    controls = json.loads(Path(__file__).parents[1].joinpath("compact/results.json").read_text())
    last = json.loads(Path(__file__).parents[1].joinpath("projection/results.json").read_text())
    tests, _ = load(repo, "score")
    outcomes = evaluate(frozen, cohort.models, tests, controls, last)
    primary = [data["methods"]["folded4_convex"] for data in outcomes.values()]
    return dict(domains=outcomes, passes=all(x["within"] for x in primary), pipe=ipc,
                primary_wins={k: all(x[k]["beats"] for x in primary)
                              for k in ("vs_full", "vs_hard", "vs_random")},
                charges={str(r): charges(r)[1] for r in SETTINGS},
                audit={k: {name: spread(values) for name, values in records.items()}
                       for k, records in log.items()})


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
