#!/usr/bin/env python3
"""Independent rational oracle and synthetic fixed-feature learning comparison."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

Q = 1 << 24


def solve_exact(matrix, rhs):
    """Gauss-Jordan over rational numbers, independent of Rust Cholesky."""
    n = len(rhs)
    aug = [[F(v) for v in row] + [F(y)] for row, y in zip(matrix, rhs)]
    for i in range(n):
        pivot = next(j for j in range(i, n) if aug[j][i])
        aug[i], aug[pivot] = aug[pivot], aug[i]
        divisor = aug[i][i]
        aug[i] = [v / divisor for v in aug[i]]
        for j in range(n):
            if j != i:
                factor = aug[j][i]
                aug[j] = [a - factor * b for a, b in zip(aug[j], aug[i])]
    return [row[-1] for row in aug]


def integer_moments(features, targets):
    p, a = len(features[0]) + 1, len(targets[0])
    gram, rhs = [[0] * p for _ in range(p)], [[0] * p for _ in range(a)]
    for raw, values in zip(features, targets):
        z = [int(v) for v in raw] + [Q]
        for i in range(p):
            for j in range(p):
                gram[i][j] += z[i] * z[j]
            for k in range(a):
                rhs[k][i] += int(values[k]) * z[i]
    return gram, rhs


def rational_candidate(gram, rhs, anchor, lam):
    matrix = [[F(v, Q * Q) + (F(lam, Q) if i == j else 0)
               for j, v in enumerate(row)] for i, row in enumerate(gram)]
    target = [[F(v + lam * old, Q * Q) for v, old in zip(row, prior)]
              for row, prior in zip(rhs, anchor)]
    exact = [solve_exact(matrix, row) for row in target]
    words = [[round(v * Q) for v in row] for row in exact]
    p = len(gram)
    residual = [[sum(gram[i][j] * row[j] for j in range(p)) - rhs[k][i] * Q
                 + lam * (row[i] - anchor[k][i]) * Q for i in range(p)]
                for k, row in enumerate(words)]
    bound = sum((F(v, Q**3) ** 2 for row in residual for v in row), F(0)) / F(lam, Q)
    return matrix, exact, words, residual, bound


def check_probe(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    if data['schema'] != 'hepta.head-ridge.probe.v1':
        raise ValueError('unknown Rust probe schema')
    x = [row['features_q24'] for row in data['rows']]
    y = [row['targets_q24'] for row in data['rows']]
    p, a = len(x[0]) + 1, len(y[0])
    anchor = np.array(data['anchor_q24'], dtype=object).reshape(a, p).tolist()
    gram, rhs = integer_moments(x, y)
    flat = lambda rows: [v for row in rows for v in row]
    if flat(gram) != list(map(int, data['gram_q48'])) or flat(rhs) != list(map(int, data['rhs_q48'])):
        raise ValueError('Rust moments disagree with independently reconstructed rows')
    matrix, exact, words, residual, bound = rational_candidate(gram, rhs, anchor, data['lambda_q24'])
    if flat(words) != data['weights_q24']:
        raise ValueError('Rust candidate differs from nearest exact rational solution')
    if flat(residual) != list(map(int, data['normal_residual_q72'])):
        raise ValueError('Rust exact residual differs')
    edit = sum((new-old)**2 for new, old in zip(flat(words), flat(anchor)))
    if edit != int(data['edit_squared_l2_q48']):
        raise ValueError('Rust edit norm differs')
    excess = F(0)
    for quantized, optimal in zip(words, exact):
        delta = [F(w, Q) - o for w, o in zip(quantized, optimal)]
        excess += sum((delta[i]*matrix[i][j]*delta[j] for i in range(p) for j in range(p)), F(0))
    if not 0 <= excess <= bound:
        raise ValueError('exact objective bound failed')
    return dict(schema='hepta.head-ridge.rational-review.v1', passed=True,
                probe_sha256=hashlib.sha256(raw).hexdigest(), coefficients=a*p,
                exact_objective_excess=str(excess), exact_objective_upper_bound=str(bound),
                objective_excess_float=float(excess), upper_bound_float=float(bound),
                execution_scope='independent rational review of actual Rust probe output')


def run_study(seeds):
    rows = []
    for seed in range(seeds):
        rng = np.random.default_rng(20261228 + seed)
        n, d, a, workers = 192, 5, 3, 8
        xq = rng.integers(-32, 33, size=(n, d)) * (Q // 16)
        xq[:, 0] += np.repeat(np.arange(workers)-4, n//workers) * (Q//4)
        x = np.column_stack((xq/Q, np.ones(n)))
        w0 = rng.integers(-4, 5, size=(a, d+1)) * (Q//16)
        truth = rng.normal(scale=0.4, size=(a, d+1))
        yq = np.rint(np.clip(x @ truth.T + rng.normal(scale=.03, size=(n, a)), -7, 7)*Q).astype(np.int64)
        y, lamq, lam = yq/Q, Q//4, .25
        started = time.perf_counter()
        gram, rhs = integer_moments(xq, yq)
        moment_seconds = time.perf_counter()-started
        shards = [integer_moments(xx, yy) for xx, yy in zip(np.array_split(xq, workers), np.array_split(yq, workers))]
        merged_g = sum((np.array(g, dtype=object) for g, _ in shards)).tolist()
        merged_t = sum((np.array(t, dtype=object) for _, t in shards)).tolist()
        if merged_g != gram or merged_t != rhs:
            raise ValueError('integer partition invariance failed')
        matrix, _, exact_words, _, _ = rational_candidate(gram, rhs, w0.tolist(), lamq)
        s = np.array(matrix, dtype=float)
        t = np.array(rhs, dtype=float)/Q**2 + lam*w0/Q
        started = time.perf_counter()
        direct = np.linalg.solve(s, t.T).T
        direct_seconds = time.perf_counter()-started
        word_error = int(np.max(np.abs(np.rint(direct*Q).astype(np.int64)-np.array(exact_words))))
        p, online = np.eye(d+1)/lam, w0/Q
        for z, value in zip(x, y):
            k = p @ z / (1 + z @ p @ z)
            online = online + np.outer(value-online @ z, k)
            p = p - np.outer(k, z @ p)
        local = [np.linalg.solve(np.array(g, dtype=float)/Q**2 + lam*np.eye(d+1),
                                 (np.array(t0, dtype=float)/Q**2+lam*w0/Q).T).T for g, t0 in shards]
        average = np.mean(local, axis=0)
        wrong_prior = np.linalg.solve(s + (workers-1)*lam*np.eye(d+1),
                                      (t + (workers-1)*lam*w0/Q).T).T
        started = time.perf_counter()
        gradient = w0/Q
        step = 1/np.linalg.eigvalsh(s)[-1]
        for iteration in range(1, 10001):
            gradient -= step*(gradient @ s-t)
            if np.max(np.abs(gradient @ s-t)) <= 1e-10:
                break
        gradient_seconds = time.perf_counter()-started
        test_x = np.column_stack((rng.uniform(-2, 2, size=(1024, d)), np.ones(1024)))
        test_y = test_x @ truth.T
        loss = lambda w: float(np.mean((test_x @ w.T-test_y)**2))
        rows.append(dict(seed=seed, workers=workers, rows=n, feature_width=d,
                         centralized_equals_merged_integer_moments=True,
                         float_vs_rational_q24_max_words=word_error,
                         rls_max_parameter_error=float(np.max(np.abs(online-direct))),
                         averaged_weight_max_error=float(np.max(np.abs(average-direct))),
                         repeated_prior_max_error=float(np.max(np.abs(wrong_prior-direct))),
                         direct_test_mse=loss(direct), rls_test_mse=loss(online),
                         averaged_weight_test_mse=loss(average), gd_test_mse=loss(gradient),
                         gd_iterations=iteration, moment_seconds=moment_seconds,
                         solve_seconds=direct_seconds, gd_seconds=gradient_seconds))
    if any(r['float_vs_rational_q24_max_words'] or r['rls_max_parameter_error'] > 1e-10 for r in rows):
        raise ValueError('fixed-feature numerical comparison failed')
    return dict(schema='hepta.fixed-feature.partition-study.v1', synthetic=True,
                seeds=seeds, rows=rows, python=platform.python_version(), numpy=np.__version__,
                linear_scalar_counterexample={'local_average':'1/4','global_once_prior':'1/11','duplicated_prior':'1/12'},
                scope='fixed features, no encoder training, no network, no HIA execution',
                timing_scope='small CPU linear systems; gradient method reuses same moments; no full-model BP speed claim')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--probe', type=Path)
    parser.add_argument('--seeds', type=int, default=20)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.seeds <= 100:
        raise ValueError('use a fresh output file and 1..100 seeds')
    result = check_probe(args.probe) if args.probe else run_study(args.seeds)
    result['source_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}, allow_nan=False))


if __name__ == '__main__':
    main()
