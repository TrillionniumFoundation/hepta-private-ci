"""Fit all policies before projecting held-out tasks. No cross-source trial rows."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

from ..policy import Inputs, PINS, Panel, fit, load, packet
from ..selector import K, N, RIDGE, check, decode
from ..study import task_scores
from .binary import execute
from .optimize import full, grouped, summary
from .sketch import Replay, octets, quantize, split


VARIANTS = {"g16": (16, 16), "g4": (4, 16), "g1": (1, 16), "g16_u8": (16, 8)}
ARMS = ("full", *VARIANTS, "solo", "calibrated", "refit")
COHORTS = {
    # Partition count, number admitted and replication factor.
    "base12": (1, 1, 1), "fixed24": (2, 2, 1), "fixed48": (4, 4, 1),
    "anchor12": (4, 1, 1), "add24": (4, 2, 1), "copy24": (4, 1, 2), "copy48": (4, 1, 4),
}


def shard(panel, parts, r):
    p = panel.inputs
    check(0 <= r < parts <= p.n, "partition")
    mask = p.task % parts == r
    n = len(range(r, p.n, parts))
    keys = tuple(p.raw[k] for k in np.flatnonzero(mask))
    inputs = Inputs(keys, p.bins[mask], p.task[mask] // parts, n)
    check(np.all(np.bincount(inputs.task, minlength=n) > 0), "empty task")
    return Panel(inputs, panel.y[mask])


@dataclass(frozen=True)
class Cohort:
    models: tuple
    refit: tuple
    packets: tuple
    local: tuple
    coverage: dict


def prepare(training, parts, active, copies):
    check(len(training) == N and 1 <= active <= parts and copies >= 1, "cohort")
    rows = [tuple(shard(p, parts, r) for p in pair) for r in range(active) for pair in training]
    coverage = dict(unique_endpoints=len(rows), copies=copies)
    for k, title in enumerate(("fit", "validation")):
        # Every four trial rows share each task allocation.
        coverage[title] = dict(tasks=sum(pair[k].inputs.n for pair in rows[::4]),
                               actions=sum(len(pair[k].y) for pair in rows))
    models = tuple(fit(item[0]) for item in rows)
    refit = tuple(fit(*item) for item in rows)
    packets = tuple(packet(m, pair[1]) for m, pair in zip(models, rows, strict=True))
    return Cohort(models * copies, refit * copies, packets * copies,
                  tuple(map(decode, packets)) * copies, coverage)


def central(n):
    # Extrapolated old format. Above 255 endpoints allow an expanded address.
    width = octets(n)  # n itself addresses the coordinator
    header = 19 + 2 * (width - 1)
    upload = n * (header + 18 * K)
    return dict(explicit=upload + n * (header + (n - 1) * (width + 8 + 2 * K)),
                compact64=upload + n * (header + 8 * K), compact16=upload + n * (header + 2 * K))


@dataclass(frozen=True)
class Frozen:
    cohort: Cohort
    priors: np.ndarray

    def predict(self, i, inputs):
        model = self.cohort.models[i]
        q, s = model.predict(inputs)
        changes = (self.priors[i] - model.prior)[:, inputs.bins].T
        preds = np.column_stack((q[:, None] + s[:, None] * changes,
                                 self.cohort.refit[i].predict(inputs)[0]))
        check(preds.shape == (len(q), len(ARMS)) and
              ((preds >= -1e-12) & (preds <= 1 + 1e-12)).all(), "predictions")
        return preds


def array(results):
    return np.stack([x.prior for x in results])


def freeze(cohort, pipes=False):
    local = cohort.local
    n = len(local)
    p, u, b = map(np.stack, zip(*local, strict=True))
    reference = full(local)
    values = [array(reference)]
    report = dict(n=n, coverage=cohort.coverage, central_bytes=central(n),
                  full=summary(reference, reference))
    copies = cohort.coverage["copies"]
    if copies > 1:
        effective = array(full(local[:N], ridge=RIDGE / copies))
        err = float(np.abs(effective - values[0][:N]).max())
        check(err < 1e-6, "repeated prior identity")
        report["copy_ridge_error"] = err
    for name, (limit, bits) in VARIANTS.items():
        q = quantize(p, bits)
        wire = Replay(n, bits)
        totals, own = split(q, limit, wire)
        results = grouped(local, q, bits, totals, own)
        values.append(array(results))
        info = summary(results, reference)
        info.update(traffic=wire.report(), sizes=totals[:, 0].tolist())
        if pipes and limit == 16:
            actual = execute(cohort.packets, bits, limit, values[-1])
            check(actual["peer_bytes"] == wire.written, "pipe bytes")
            info["pipe"] = actual
        report[name] = info
    values.extend((p, np.clip(p + u / (b + RIDGE), 0., 1.)))
    return Frozen(cohort, np.stack(values, axis=1)), report


def interval(diff):
    draws = np.random.default_rng(2412267).integers(0, len(diff), (4000, len(diff)))
    ci = np.quantile(diff[draws].mean(axis=1), [.025, .975], axis=0)
    loss, hit = diff.mean(axis=0)
    return dict(brier_delta=float(loss), hit_delta=float(hit),
                brier_interval=ci[:, 0].tolist(), hit_interval=ci[:, 1].tolist())


def score(frozen, tests, recipients, anchor=None):
    check(0 < recipients <= len(frozen.cohort.local) and recipients % N == 0, "receivers")
    result = {}
    for start, domain in enumerate(PINS):
        trials, drift = [], []
        for j in range(start * 4, start * 4 + 4):
            (test,) = tests[j]
            group = []
            for i in range(j, recipients, N):
                predictions = frozen.predict(i, test.inputs)
                alternate = Panel(test.inputs, 1 - test.y)
                check(np.array_equal(predictions, frozen.predict(i, alternate.inputs)), "labels")
                group.append(task_scores(test.inputs, test.y, predictions))
            trials.append(np.stack(group).mean(axis=0))
            if anchor:
                check(recipients == N, "fixed anchor")
                base = anchor.predict(j, test.inputs)
                drift.append(np.abs(predictions - base))
                trials[-1] = np.concatenate((trials[-1], task_scores(test.inputs, test.y, base)), axis=1)
        mean = np.stack(trials).mean(axis=0)
        check(np.isfinite(mean).all(), "empty trial")
        metrics = {key: dict(brier=float(x), hit=float(y))
                   for key, (x, y) in zip(ARMS, mean[:, :len(ARMS)].mean(axis=0), strict=True)}
        comparison = interval(mean[:, 1] - mean[:, 0])
        item = dict(metrics=metrics, primary_vs_full=comparison,
                    within_tolerance=(comparison["brier_delta"] <= .001 and comparison["hit_delta"] >= -.005))
        if anchor:
            distance = np.concatenate(drift)
            item["change_from_anchor12"] = {
                arm: dict(**interval(mean[:, k] - mean[:, k + len(ARMS)]),
                          mean_row_drift=float(distance[:, k].mean()),
                          max_row_drift=float(distance[:, k].max()))
                for k, arm in enumerate(("full", "g16"))}
        result[domain] = item
    return result


def run(repo, pipes=True):
    training, _ = load(repo, "fit")
    policies, models = {}, {}
    for name, cohort in COHORTS.items():
        policies[name], models[name] = freeze(prepare(training, *cohort), pipes and name == "fixed48")
    # All weights and cluster choices are now fixed.
    del training
    tests, counts = load(repo, "score")
    scores = {}
    for name in (*COHORTS, "add48"):
        policy = policies["fixed48" if name == "add48" else name]
        anchor = name.startswith(("copy", "add"))
        recipients = N if anchor else len(policy.cohort.local)
        scores[name] = score(policy, tests, recipients, policies["anchor12"] if anchor else None)
    old = json.loads(Path(__file__).parents[1].joinpath("results.json").read_bytes())
    errors = [abs(scores["base12"][d]["metrics"]["full"][metric] -
                  old["domains"][d]["metrics"]["full"][metric]) for d in PINS for metric in ("brier", "hit")]
    check(max(errors) < 1e-7, "parent study mismatch")
    return dict(models=models, scores=scores, original_metric_difference=max(errors),
                score_counts={d: counts[d]["score"]["tasks"] for d in PINS},
                primary=all(x["within_tolerance"] for x in scores["fixed48"].values()))


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2, allow_nan=False))
