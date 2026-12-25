"""Post hoc slot sensitivity. Preset live checks and a vectorized finite census."""
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np

from ..online import soft
from ..runtime.worker import K, N, check
from .fixture import execute
from .verify import audit


ALTERNATING = (0, 4, 1, 5, 2, 6, 3, 7)


def cycles():
    order = np.array([(0, *tail) for tail in permutations(range(1, N)) if tail[0] < tail[-1]])
    crossed = ((order // 4) != (np.roll(order, 1, axis=1) // 4)).sum(axis=1)
    control = {int(np.flatnonzero(crossed == k)[0]) for k in (2, 4, 6, 8)}
    control.add(int(np.flatnonzero((order == ALTERNATING).all(axis=1))[0]))
    check(len(order) == 2520 and np.array_equal(order[0], np.arange(N)), "canonical cycles")
    return order, crossed, sorted(control)


def presets(tasks, order, control):
    direct = {}
    for index in control:
        ring = order[index]
        sequence = [[task[i] for i in ring] for task in tasks]
        actual = execute(sequence, "ring", False)
        scores, report = audit(sequence, "ring", False, actual)
        original = np.argsort(ring)
        p = [[row[i][:, 2] for i in original] for row in actual[0]]
        metrics = np.nanmean(scores[:, original, 2].reshape(len(tasks), 2, 4, 2), axis=(0, 2))
        direct[index] = (p, metrics, report)
    return direct


def project_all(z):
    ranked = np.sort(z, axis=-1)[..., ::-1]
    shifts = (np.cumsum(ranked, axis=-1) - 1.) / np.arange(1, K + 1)
    offset = (ranked > shifts).sum(axis=-1, keepdims=True) - 1
    return np.maximum(z - np.take_along_axis(shifts, offset, axis=-1), 0.)


def census(tasks, order, live):
    # State indexed by original stream, physically reordered only for communication.
    m = len(order)
    row = np.arange(m)[:, None]
    local = np.zeros((N, K))
    previous = soft(local)
    tracker = np.broadcast_to(previous, (m, N, K)).copy()
    trust = np.zeros((m, N, 2))
    totals = np.zeros((m, N, 2))
    counts = np.zeros(N)
    worst = {i: 0. for i in live}
    for t, batch in enumerate(tasks):
        u = soft(local)
        tracker += u - previous
        previous = u
        if 1 <= t <= 112 and t * 49 // 112 != (t - 1) * 49 // 112:
            physical = tracker[row, order]
            tracker[row, order] = (physical + np.roll(physical, 1, axis=1)
                                   + np.roll(physical, -1, axis=1)) / 3.
        check(np.max(np.abs(tracker.mean(axis=1) - u.mean(axis=0))) < 1e-12, "conservation")
        pooled = project_all(tracker)
        alpha = soft(trust.reshape(-1, 2)).reshape(m, N, 2)
        # All actions below use the pre-task arrays even though the evaluator
        # already holds the complete archive.
        for i, (x, y) in enumerate(batch):
            if not len(y):
                continue
            own = x @ u[i]
            peer = pooled[:, i] @ x.T
            blend = alpha[:, i, 0:1] * own + alpha[:, i, 1:2] * peer
            for k, (p, _, _) in live.items():
                worst[k] = max(worst[k], float(np.max(np.abs(blend[k] - p[t][i]))))
            totals[:, i, 0] += ((blend - y)**2).mean(axis=1)
            correct = ((blend > 0.5 + 1e-12) & (y == 1)) | ((blend < 0.5 - 1e-12) & (y == 0))
            totals[:, i, 1] += correct.mean(axis=1)
            counts[i] += 1
            local[i] += ((x - y[:, None])**2).mean(axis=0)
            trust[:, i, 0] += ((own - y)**2).mean()
            trust[:, i, 1] += ((peer - y)**2).mean(axis=1)
    result = totals.reshape(m, 2, 4, 2).sum(axis=2) / counts.reshape(2, 4).sum(axis=1)[:, None]
    for k, (_, metrics, _) in live.items():
        worst[k] = max(worst[k], float(np.max(np.abs(metrics - result[k]))))
        check(worst[k] <= 1e-12, "live mismatch")
    return result, worst


def summarize(values, baselines):
    out = {"cycles": len(values)}
    for name, metric in (("o4", values[:, 0]), ("gpt", values[:, 1])):
        out[name] = {key: np.quantile(metric[:, j], [0., .5, 1.]).tolist()
                     for j, key in enumerate(("brier", "accuracy"))}
    for name, base in baselines.items():
        passes = (values[:, :, 0] < base[:, 0]) & (values[:, :, 1] > base[:, 1] + 1e-12)
        out["vs_" + name] = dict(o4=int(passes[:, 0].sum()), gpt=int(passes[:, 1].sum()),
                                 both=int(passes.all(axis=1).sum()),
                                 fraction=float(passes.all(axis=1).mean()))
    return out


def experiment(tasks):
    order, crossed, control = cycles()
    live = presets(tasks, order, control)
    values, worst = census(tasks, order, live)
    prior = json.loads(Path(__file__).with_name("results.json").read_bytes())["conditions"]
    def baseline(name):
        return np.array([[prior[name]["sources"][src]["blend"][key]
                          for key in ("brier", "accuracy")] for src in ("o4", "gpt")])
    check(np.max(np.abs(values[0] - baseline("ring"))) < 1e-12, "published ring drift")
    refs = {name: baseline(name) for name in ("self", "periodic")}
    bands = {str(k): summarize(values[crossed == k], refs) for k in (2, 4, 6, 8)}
    actual = []
    for k, (_, _, report) in live.items():
        check(report["frames"] == 784, "direct traffic")
        actual.append(dict(index=k, slots=order[k].tolist(), crossed=int(crossed[k]),
                           vector_error=worst[k], audit_error=report["max_forecast_error"],
                           states=report["signed_trajectory_match"], bytes=report["exchange"],
                           o4=values[k, 0].tolist(), gpt=values[k, 1].tolist()))
    return dict(all=summarize(values, refs), strata=bands, live=actual,
                ranges=["minimum", "median", "maximum"], metrics=["brier", "accuracy"])


def run(chain, hepta, compiler, train, target, binaries):
    from ..study import fit, stream
    maps, heads, _ = fit(chain, hepta, compiler, train, binaries)
    roster, a = stream(target, "o4", binaries, maps, heads)
    other, b = stream(target, "gpt", binaries, maps, heads)
    check(roster == other and len(roster) == 114, "roster")
    return experiment([x + y for x, y in zip(a, b, strict=True)])


if __name__ == "__main__":
    print(json.dumps(run(*map(Path, sys.argv[1:])), sort_keys=True, indent=2, allow_nan=False))
