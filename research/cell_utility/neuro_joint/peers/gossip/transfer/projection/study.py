"""Retrospective matched-byte prior partitions, frozen before score projection."""
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import PINS, load
from ..selector import N as TRIALS, check
from ..study import task_scores
from ..compact.fields import INDEX, N, narrow
from ..compact.protocols import priors
from ..scaling.optimize import fit_weights, full
from ..scaling.study import interval, prepare
from .assignment import D, G, RULES, SCHEDULE, SEEDS, assign, neighbors, own_row
from .equal import cost, replay
from .pipes import execute


METHODS = (*RULES, "fixed")


def spectrum(p):
    s = np.linalg.svd(p - p.mean(axis=0), compute_uv=False)
    total = float(s @ s)
    return total, float((s[G-1:] @ s[G-1:]) / total) if total else 0.


def partition(p, labels, total):
    counts = np.bincount(labels, minlength=G)
    sums = np.zeros((G, D))
    np.add.at(sums, labels, p)
    means = sums / np.maximum(1, counts[:, None])
    residual = float(np.sum((p - means[labels])**2))
    information = dict(occupied=int(np.count_nonzero(counts)),
                       effective=float(N*N/(counts @ counts)),
                       largest=int(counts.max()),
                       residual=residual / total if total else 0.)
    return counts, sums, information


def unrestricted_summary(item, group, counts, sums):
    # Diagnostic only. This requires an exact mean with additional bits.
    other = counts.copy()
    other[group] -= 1
    numerator = sums.copy()
    numerator[group] -= item[0]
    use = other > 0
    return fit_weights(item, other[use], numerator[use] / other[use, None])


def trial(local, p, reference, total, lower, step):
    name, seed = SCHEDULE[step]
    group = np.array([assign(name, seed, i, row) for i, row in enumerate(p)])
    table, padding = replay(p, group, step)
    counts, sums, info = partition(p, group, total)
    check(np.array_equal(table[:, 0], counts) and info["residual"] + 1e-12 >= lower,
          "rank floor or bucket totals")
    paid, diagnostic = [], []
    for i, item in enumerate(local):
        own = own_row(item[0], group[i])
        paid.append(fit_weights(item, *neighbors(own, table)))
        diagnostic.append(unrestricted_summary(item, group[i], counts, sums))
    base = np.array([x.value for x in reference])
    ideal = np.array([x.value for x in diagnostic])
    observed = np.array([x.value for x in paid])
    check(np.all(ideal <= base + 1e-10), "unrounded restriction exceeds full")
    info.update(padding=padding, restriction_loss=float((base - ideal).mean()),
                rounding_loss=float((ideal - observed).mean()),
                max_gap=max(x.gap for x in paid + diagnostic))
    return priors(paid), priors(diagnostic), info


def rows(name):
    return np.array([i for i, (rule, _) in enumerate(SCHEDULE) if rule == name])


def spread(values):
    return dict(mean=float(np.mean(values)), low=float(np.min(values)),
                high=float(np.max(values)), median=float(np.median(values)))


def geometry(audit):
    result = {}
    for name in METHODS:
        selected = [audit[i] for i in rows(name)]
        result[name] = {key: spread([x[key] for x in selected]) for key in audit[0]}
    return result


def forecast(model, inputs, priors_):
    slots = INDEX[inputs.bins]
    check((slots >= 0).all(), "invalid visible feature")
    q, s = model.predict(inputs)
    adjustment = priors_[:, slots].T - model.prior[inputs.bins, None]
    result = q[:, None] + s[:, None] * adjustment
    check(np.all((result >= -1e-12) & (result <= 1 + 1e-12)), "invalid posterior")
    return result


def evaluate(models, tests, frozen, controls):
    # Average across shards of a trial, then trials, then seeds. Each task
    # contributes exactly once even though forecasts are replayed many times.
    report = {}
    for j, domain in enumerate(PINS):
        trials = []
        for t in range(j * 4, j * 4 + 4):
            (test,) = tests[t]
            replicas = []
            for i in range(t, N, TRIALS):
                probs = forecast(models[i], test.inputs, frozen[:, i])
                replicas.append(task_scores(test.inputs, test.y, probs))
            trials.append(np.stack(replicas).mean(axis=0))
        scores = np.stack(trials).mean(axis=0)
        check(np.isfinite(scores).all(), "empty score task")
        direct = scores[:, -1]
        paid, exact = np.split(scores[:, :-1], 2, axis=1)
        iid = paid[:, rows("iid")].mean(axis=1)
        old = controls["scores"]["all92"][domain]["metrics"]
        for actual, key in ((direct, "direct"), (paid[:, -1], "tree6")):
            target = np.array([old[key]["brier"], old[key]["hit"]])
            check(np.max(np.abs(target - actual.mean(axis=0))) < 1e-10, "control drift")
        methods = {}
        for name in METHODS:
            chosen = rows(name)
            seed_means = paid[:, chosen].mean(axis=0)
            mean = paid[:, chosen].mean(axis=1)
            unrounded = exact[:, chosen].mean(axis=1)
            loss, hits = (mean - direct).mean(axis=0)
            vs_iid = interval(mean - iid)
            exact_loss, exact_hit = unrounded.mean(axis=0)
            methods[name] = dict(
                brier=spread(seed_means[:, 0]), hit=spread(seed_means[:, 1]),
                diagnostic=dict(brier=float(exact_loss), hit=float(exact_hit)),
                vs_full=interval(mean - direct), vs_iid=vs_iid,
                within_full=bool(loss <= .001 and hits >= -.005),
                beats_random=bool(vs_iid["brier_interval"][1] < 0 and vs_iid["brier_delta"] < 0))
        reference = {name: {key: old[name][key] for key in ("brier", "hit")}
                     for name in ("direct", "previous", "solo", "refit", "central16", "central8")}
        report[domain] = dict(tasks=len(scores), methods=methods, reference=reference)
    return report


def run(repo, live=True):
    training, _ = load(repo, "fit")
    cohort = prepare(training, 4, 4, 1)
    local = [narrow(item) for item in cohort.local]
    p = np.stack([record[0] for record in local])
    reference = full(local)
    total, lower = spectrum(p)
    attempts = [trial(local, p, reference, total, lower, step) for step in range(len(SCHEDULE))]
    paid, exact, audit = zip(*attempts, strict=True)
    if live:
        ipc = execute(cohort.packets, paid, [x["padding"] for x in audit])
    else:
        ipc = None
    frozen = np.stack((*paid, *exact, priors(reference)))
    del training
    # The prior results are read only for controls, after fitting.
    controls = json.loads(Path(__file__).parents[1].joinpath("compact/results.json").read_bytes())
    tests, _ = load(repo, "score")
    outcomes = evaluate(cohort.models, tests, frozen, controls)
    reference_bytes = {key: controls["totals"][key]["final_cold"]
                       for key in next(iter(outcomes.values()))["reference"]}
    primary = [value["methods"]["folded"] for value in outcomes.values()]
    passes = all(m["within_full"] and m["beats_random"] for m in primary)
    return dict(seeds=len(SEEDS), per_draw=cost(), pipe=ipc, control_cold_bytes=reference_bytes,
                total_variation=total, rank_seven_floor=lower,
                geometry=geometry(audit), domains=outcomes,
                passes=passes and cost()["total"] < reference_bytes["central16"])


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
