"""Freeze all policies before opening the test partition. Only aggregate scores leave."""
from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
from secrets import token_bytes
import subprocess
import sys

import numpy as np

from ...runtime.worker import HEADER, check, read, send
from .policy import PINS, Panel, fit, load, packet, weight
from .selector import MODES, N, RIDGE, SERVICE, apply, prior, solve


ARMS = ("pair", "solo", "calibrated", "refit", "mean", "full", "random")


def transport(packets, mode):
    token = token_bytes(8)
    stream = BytesIO()
    for i, payload in enumerate(packets):
        send(stream, b"V", token, i, SERVICE, 0, payload)
    path = Path(__file__).with_name("selector.py").resolve()
    env = dict(OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
    reply = subprocess.run([sys.executable, "-I", "-B", str(path), mode, token.hex()],
                           input=stream.getvalue(), stdout=subprocess.PIPE, env=env,
                           timeout=60, check=True)
    channel = BytesIO(reply.stdout)
    bodies = []
    for i in range(N):
        op, key, src, dst, tick, body = read(channel)
        check((op, key, src, dst, tick) == (b"D", token, SERVICE, i, 0), "delivery")
        bodies.append(body)
    check(channel.read(1) == b"", "extra response")
    return bodies, dict(upload=stream.tell(), download=len(reply.stdout),
                        total=stream.tell() + len(reply.stdout), frames=2 * N, header=HEADER.size)


@dataclass(frozen=True)
class Frozen:
    models: tuple
    refitted: tuple
    calibration: np.ndarray
    delivered: dict
    math: dict

    def predict(self, i, inputs):
        q, s = self.models[i].predict(inputs)
        bins = inputs.bins
        own = self.models[i].prior[bins]
        def senders(mode):
            return q + s * (self.delivered[mode][i, bins] - own)
        calibrated = q + s * self.calibration[i, bins]
        refit = self.refitted[i].predict(inputs)[0]
        table = np.column_stack((senders("pair"), q, calibrated, refit,
                                 senders("mean"), senders("full")))
        difference = self.math["p"][:, bins].T - own[:, None]
        proposals = q[:, None] + self.math["alpha"][i] * s[:, None] * difference
        check(((table >= -1e-12) & (table <= 1 + 1e-12)).all(), "readout range")
        check(np.max(np.abs(table[:, 0] - proposals[:, self.math["assigned"][i]])) <= 1e-12,
              "pair packet vs direct")
        return table, proposals


def verify_validation(frozen, parts):
    solution = frozen.math
    errors = []
    for i, (_, validation) in enumerate(parts):
        p, y = validation.inputs, validation.y
        w = weight(p)
        votes, candidates = frozen.predict(i, p)
        loss = w @ ((votes[:, 1] - y)**2)
        costs = w @ ((candidates - y[:, None])**2)
        errors.append(np.max(np.abs(loss - costs - RIDGE * solution["alpha"][i]**2
                                    - solution["gain"][i])))
        for key in ("full", "mean", "calibrated"):
            j = ARMS.index(key)
            correction = frozen.calibration[i] if key == "calibrated" else (
                prior(solution, key, i) - solution["p"][i])
            expected = 2 * (solution["u"][i] @ correction) - solution["b"][i] @ (correction**2)
            errors.append(abs(loss - w @ ((votes[:, j] - y)**2) - expected))
    check(max(errors) < 1e-12, "moment reduction")
    return float(max(errors))


def freeze(parts):
    models = tuple(fit(training) for training, _ in parts)
    refit = tuple(fit(*pair) for pair in parts)
    packets = [packet(model, part[1]) for model, part in zip(models, parts, strict=True)]
    solution = solve(packets)
    order = np.random.default_rng(2412267).permutation(N)
    shuffled = solve([packets[i] for i in order])
    check(np.array_equal(order[shuffled["assigned"]], solution["assigned"][order]), "renaming")
    delivery, costs = {}, {}
    for mode in MODES:
        bodies, costs[mode] = transport(packets, mode)
        values = np.stack([apply(body, model.prior, mode) for body, model in zip(bodies, models, strict=True)])
        for i in range(N):
            if mode == "random":
                j = solution["random"][i]
                expected = solution["p"][i] + solution["alpha"][i, j] * (
                    solution["p"][j] - solution["p"][i])
            else:
                expected = prior(solution, "full" if mode == "compact" else mode, i)
            check(np.max(np.abs(expected - values[i])) < 1e-12, "wire differs from solution")
        delivery[mode] = values
    check(costs["pair"] == costs["random"], "packet parity")
    p = solution["p"]
    correction = np.clip(solution["u"] / (solution["b"] + RIDGE), -p, 1 - p)
    frozen = Frozen(models, refit, correction, delivery, solution)
    selection = dict(solution["report"], max_moment_error=verify_validation(frozen, parts),
                     permutation_check=True, costs=costs)
    return frozen, selection


def task_scores(inputs, labels, predictions):
    # No label appears in the forecast API. Count a probability tie as a miss.
    result = np.full((inputs.n, predictions.shape[1], 2), np.nan)
    for j in range(inputs.n):
        mask = inputs.task == j
        if mask.any():
            x, y = predictions[mask], labels[mask, None]
            good = ((x > .5 + 1e-12) & (y == 1)) | ((x < .5 - 1e-12) & (y == 0))
            result[j, :, 0] = ((x - y)**2).mean(axis=0)
            result[j, :, 1] = good.mean(axis=0)
    return result


def one_domain(frozen, tests, first):
    sol = frozen.math
    outcomes, all_pairs = [], []
    nonzero = []
    for i in range(first, first + 4):
        (test,) = tests[i]
        values, options = frozen.predict(i, test.inputs)
        # Perturb only scoring labels, keep the recorded visible prefixes fixed.
        alternate = Panel(test.inputs, 1 - test.y)
        repeat = frozen.predict(i, alternate.inputs)
        check(np.array_equal(values, repeat[0]) and np.array_equal(options, repeat[1]), "label leak")
        base = task_scores(test.inputs, test.y, values)
        choices = task_scores(test.inputs, test.y, options)
        random = np.delete(choices, i, axis=1).mean(axis=1, keepdims=True)
        outcomes.append(np.concatenate((base, random), axis=1))
        all_pairs.append(choices[:, sol["alternatives"][:, i]])
        if sol["alpha"][i, sol["assigned"][i]] > 0:
            nonzero.append(i)
    mean = np.nanmean(np.stack(outcomes), axis=0)
    cross = np.nanmean(np.stack(all_pairs), axis=0)
    check(np.isfinite(mean).all() and np.isfinite(cross).all(), "empty entire task")
    check(np.allclose(cross.mean(axis=1), mean[:, -1], atol=1e-12, rtol=0), "matching expectation")
    metrics = {name: dict(brier=float(x), hit=float(y))
               for name, (x, y) in zip(ARMS, mean.mean(axis=0), strict=True)}
    draws = np.random.default_rng(2412267).integers(0, len(mean), (4000, len(mean)))
    comparisons = {}
    for j, name in enumerate(ARMS[1:], 1):
        difference = mean[:, 0] - mean[:, j]
        lo, hi = np.quantile(difference[:, 0][draws].mean(axis=1), [.025, .975])
        loss, hits = difference.mean(axis=0)
        comparisons[name] = dict(delta=float(loss), hit_delta=float(hits),
                                 interval=[float(lo), float(hi)],
                                 passes=bool(loss < 0 and hi < 0 and hits >= 0))
    averaged = cross.mean(axis=0)
    destination = {domain: sum(sol["assigned"][i] // 4 == j for i in nonzero)
                   for j, domain in enumerate(PINS)}
    return dict(metrics=metrics, differences=comparisons, active=len(nonzero),
                active_partners={d: int(v) for d, v in destination.items()},
                nominal_cross=int(sum(sol["assigned"][i] // 4 != i // 4
                                      for i in range(first, first + 4))),
                active_cross=int(sum(sol["assigned"][i] // 4 != i // 4 for i in nonzero)),
                random_range=dict(brier=np.quantile(averaged[:, 0], [0., .5, 1.]).tolist(),
                                  hit=np.quantile(averaged[:, 1], [0., .5, 1.]).tolist()),
                lower_brier_count=int((averaged[:, 0] < metrics["pair"]["brier"] - 1e-12).sum()),
                passes=all(v["passes"] for v in comparisons.values()))


def run(repo):
    training, training_counts = load(repo, "fit")
    fixed, selection = freeze(training)
    del training
    tests, test_counts = load(repo, "score")
    results = {d: one_domain(fixed, tests, i * 4) for i, d in enumerate(PINS)}
    return dict(selection=selection, coverage={d: {**training_counts[d], **test_counts[d]}
                                              for d in PINS},
                domains=results, passes=all(x["passes"] for x in results.values()))


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, sort_keys=True, allow_nan=False))
