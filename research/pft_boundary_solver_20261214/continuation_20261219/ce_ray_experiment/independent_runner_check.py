"""Independent dense-vocabulary and high-precision checks of the cache runner."""

import argparse
import hashlib
import json
from pathlib import Path
import time

import mpmath as mp
import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp, softmax

import run_cache_ray as runner


def check(output):
    started = time.perf_counter()
    paths = dict(runner.source_paths(), independent_runner_check=Path(__file__))
    pins = {name: hashlib.sha256(p.read_bytes()).hexdigest() for name, p in paths.items()}
    mp.mp.dps = 70
    maxima = np.zeros(5)
    cases = []
    for seed in (10, 91, 223, 1023):
        rng = np.random.default_rng(seed)
        n, m, d, vocabulary = 7, 5, 3, 7
        classes = np.array([0, 2, 5], dtype=np.int64)
        labels = np.resize(classes, n)
        hidden, protected = rng.normal(size=(n, d)), rng.normal(size=(m, d))
        logits = rng.normal(size=(n, vocabulary))
        outside = np.setdiff1d(np.arange(vocabulary), classes)
        residual = softmax(logits, axis=1)
        residual[np.arange(n), labels] -= 1
        gradient0 = hidden.T @ residual[:, classes] / n
        training = dict(hidden=hidden, protected_hidden=protected, classes=classes, labels=labels,
            class_logits=logits[:, classes], rest_logsumexp=logsumexp(logits[:, outside], axis=1),
            maximum_logits=logits.max(axis=1), own_logits=logits[np.arange(n), labels],
            parent_nll=logsumexp(logits, axis=1) - logits[np.arange(n), labels], parent_gradient=gradient0)
        calibration = dict(adaptation_hidden=rng.normal(size=(4, d)), adaptation_logits=rng.normal(size=(4, vocabulary)),
                           protection_hidden=rng.normal(size=(3, d)), protection_logits=rng.normal(size=(3, vocabulary)))
        protocol = json.loads((runner.HERE / 'PROTOCOL.json').read_text())
        protocol['dimensions'] = dict(training_rows=n, protected_training_rows=m, features=d,
            writable_classes=len(classes), vocabulary=vocabulary, adaptation_calibration_rows=4,
            protection_calibration_rows=3)
        candidate = dict(delta=rng.normal(scale=0.1, size=(d, len(classes))), classes=classes)
        direct, _ = runner.direct_proposal(training, calibration, candidate, protocol)
        ridge = runner.ridge_parameter(training, protocol['rho'])
        beta = protocol['beta']
        q = ridge * np.eye(d) + beta * protected.T @ protected / m
        proposal_error = float(np.max(np.abs(direct['delta'] + np.linalg.inv(q) @ gradient0)))
        hmp, pmp, qmp = mp.matrix(hidden.tolist()), mp.matrix(protected.tolist()), mp.matrix(q.tolist())
        direction = direct['delta']
        objective = runner.make_objective(training, direction, protocol, 1)

        def dense(alpha):
            delta = alpha * direction
            updated = logits.copy()
            updated[:, classes] += hidden @ delta
            r = softmax(updated, axis=1)
            r[np.arange(n), labels] -= 1
            g = hidden.T @ r[:, classes] / n + q @ delta
            value = np.mean(logsumexp(updated, axis=1) - updated[np.arange(n), labels])
            value += 0.5 * np.sum(delta * (q @ delta))
            return float(value), float(np.sum(g * direction))

        for alpha in (0.0, 0.13, 0.5, 1.0):
            delta = mp.matrix((alpha * direction).tolist())
            updated = mp.matrix(logits.tolist())
            shift = hmp * delta
            for i in range(n):
                for j, column in enumerate(classes):
                    updated[i, int(column)] += shift[i, j]
            probs, residual_mp = mp.matrix(n, vocabulary), mp.matrix(n, len(classes))
            ce = mp.mpf(0)
            for i in range(n):
                mass = mp.fsum(mp.exp(updated[i, j]) for j in range(vocabulary))
                ce += mp.log(mass) - updated[i, int(labels[i])]
                for j in range(vocabulary):
                    probs[i, j] = mp.exp(updated[i, j]) / mass
                for j, column in enumerate(classes):
                    residual_mp[i, j] = probs[i, int(column)] - int(column == labels[i])
            gradient = hmp.T * residual_mp / n + qmp * delta
            value = ce / n + mp.fsum(delta[i, j] * (qmp * delta)[i, j]
                                          for i in range(d) for j in range(len(classes))) / 2
            gap = mp.fsum(gradient[i, j] * (qmp ** -1 * gradient)[i, j]
                            for i in range(d) for j in range(len(classes))) / 2
            gm = np.array(gradient.tolist(), dtype=float)
            got_gradient = runner.objective_gradient(training, np.array(delta.tolist(), float), ridge, beta)
            got_value = runner.objective_value(training, np.array(delta.tolist(), float), ridge, beta)['regularized_ce']
            evaluation = objective.evaluate(alpha)
            got_gap = 0.5 * np.sum(got_gradient * np.linalg.solve(q, got_gradient))
            errors = np.array([abs(got_value - float(value)), np.max(np.abs(got_gradient - gm)),
                abs(evaluation.value - float(value)), abs(evaluation.derivative - float(np.sum(gm * direction))),
                abs(got_gap - float(gap))])
            maxima = np.maximum(maxima, errors)
            if np.any(errors > 1e-10):
                raise AssertionError((seed, alpha, errors.tolist()))
        report, _ = runner.analyze(training, calibration, direct, protocol)
        lower, upper = report['preservation']['interval']
        if dense(lower)[1] >= 0:
            optimum = lower
        elif dense(upper)[1] <= 0:
            optimum = upper
        else:
            optimum = brentq(lambda a: dense(a)[1], lower, upper, xtol=5e-15)
        observed = report['partitions'][0]
        difference = dense(observed['alpha'])[0] - dense(optimum)[0]
        if difference > observed['gap_upper_diagnostic'] + 1e-11:
            raise AssertionError((difference, observed))
        cases.append(dict(seed=seed, proposal_maximum_error=proposal_error,
            dense_brent_alpha=optimum, ray_alpha=observed['alpha'], dense_objective_difference=difference,
            reported_ray_gap=observed['gap_upper_diagnostic']))
    if pins != {name: hashlib.sha256(p.read_bytes()).hexdigest() for name, p in paths.items()}:
        raise AssertionError('source changed during independent review')
    result = dict(complete=True, source_sha256=pins, precision_decimal_digits=70, cases=cases,
        metric_order=['objective', 'full_gradient', 'ray_value', 'ray_derivative', 'matrix_gap'],
        maximum_absolute_errors=maxima.tolist(), source_unchanged=True,
        wall_seconds=time.perf_counter() - started, real_cache_read=False, final_data_read=False)
    Path(output).write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    check(parser.parse_args().out)
