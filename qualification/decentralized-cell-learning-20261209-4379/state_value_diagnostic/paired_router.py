"""One frozen retrospective fit on exposed paired expert outcomes, exact dyadic inputs."""

from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys


Q = 1 << 24
EXPECTED = 'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'


def dot(x, y):
    assert len(x) == len(y)
    return sum(a * b for a, b in zip(x, y))


def solve_spd(a, y):
    n = len(a)
    l = [[F(0)] * n for _ in a]
    d = []
    for i in range(n):
        l[i][i] = F(1)
        for j in range(i):
            l[i][j] = (a[i][j] - sum(l[i][k] * l[j][k] * d[k] for k in range(j))) / d[j]
        d.append(a[i][i] - sum(l[i][k] ** 2 * d[k] for k in range(i)))
        assert d[i] > 0
    z = []
    for i in range(n):
        z.append(y[i] - sum(l[i][j] * z[j] for j in range(i)))
    alpha = [F(0)] * n
    for i in reversed(range(n)):
        alpha[i] = z[i] / d[i] - sum(l[j][i] * alpha[j] for j in range(i + 1, n))
    assert all(dot(row, alpha) == target for row, target in zip(a, y))
    return alpha


def score(rows, predictions):
    assert len(rows) == len(predictions)
    choices = [int(value > 0) for value in predictions]
    targets = [int(row['success'][1]) - int(row['success'][0]) for row in rows]
    return {
        'success': sum(int(row['success'][choice]) for row, choice in zip(rows, choices)),
        'squared_contrast_loss_sum': sum((p - y) ** 2 for p, y in zip(predictions, targets)),
        'choices': ['AB'[v] for v in choices],
        'prediction_decimal_display': [float(v) for v in predictions],
        'exact_predictions': [str(v) for v in predictions],
    }


def serialize(x):
    if isinstance(x, F):
        return {'exact': str(x), 'decimal_display': float(x)}
    if isinstance(x, dict):
        return {k: serialize(v) for k, v in x.items()}
    if isinstance(x, list):
        return [serialize(v) for v in x]
    return x


def main(path):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == EXPECTED
    data = json.loads(raw)
    assert data['expert_order'] == ['A', 'B']
    assert data['private_grade_in_features'] is False and data['future_seeds_drawn'] is False
    assert data['new_semantic_samples'] == 0
    splits = data['splits']
    train = splits['router_fit']
    old_select = splits['router_select']
    assert len(train) == len(old_select) == 8
    all_rows = train + old_select
    assert len({r['episode']['episode_id'] for r in all_rows}) == 16
    for r in all_rows:
        assert len(r['features_q24']) == 3072
        assert all(type(x) is int and abs(x) <= 8 * Q for x in r['features_q24'])
        assert len(r['success']) == 2 and all(type(v) is bool for v in r['success'])
    # Everything defining the rule uses fit only. No mask, threshold, model,
    # regularization, or seed is selected from these results.
    xs = [r['features_q24'] for r in train]
    n = len(xs)
    sy = [int(r['success'][1]) - int(r['success'][0]) for r in train]
    mean = F(sum(sy), n)
    centered_targets = [F(y) - mean for y in sy]
    sums = [sum(v) for v in zip(*xs)]
    centered = [[n * v - s for v, s in zip(x, sums)] for x in xs]
    scale = n * Q
    cross_scaled = [sum(v * y for v, y in zip(axis, sy)) for axis in zip(*centered)]
    contrast_nonzero = sum(value != 0 for value in cross_scaled)
    gram = [[F(dot(a, b), scale ** 2) for b in centered] for a in centered]
    system = [[v + (2 if i == j else 0) for j, v in enumerate(row)] for i, row in enumerate(gram)]
    alpha = solve_spd(system, centered_targets)
    assert sum(alpha) == 0
    fit_centered = [dot(g, alpha) for g in gram]
    penalty = 2 * dot(alpha, fit_centered)
    assert penalty >= 0
    best_constant = sum(v ** 2 for v in centered_targets)
    optimum = sum((u - v) ** 2 for u, v in zip(fit_centered, centered_targets)) + penalty
    improvement = best_constant - optimum
    assert improvement == dot(centered_targets, fit_centered)
    assert (improvement > 0) == (contrast_nonzero > 0)
    output = {
        'schema': 'hepta.retrospective.paired-router-state-contrast.v1',
        'source_sha256': EXPECTED, 'encoder_digest': data['encoder_digest'],
        'fit_n': n, 'exposed_select_n': len(old_select), 'new_task_rows': 0,
        'new_expert_or_encoder_calls': 0, 'new_exact_ldlt_factorizations': 1,
        'feature_width': 3072, 'fit_nonzero_centered_contrast_coordinates': contrast_nonzero,
        'fit_constant_mean': mean, 'fit_best_constant_loss': best_constant,
        'fit_optimal_penalized_loss': optimum, 'fit_ridge_penalty': penalty,
        'fit_regularized_improvement': improvement, 'fit_system_residual_exactly_zero': True,
        'interpretation': 'Historical outcome contrast only; no behavior probability, teacher imitation, holdout or utility qualification.',
        'splits': {},
    }
    for name, rows in [('fit', train), ('exposed_select', old_select)]:
        ridge, nearest = [], []
        for row in rows:
            x = row['features_q24']
            u = [n * value - s for value, s in zip(x, sums)]
            kernel = [F(dot(v, u), scale ** 2) for v in centered]
            ridge.append(mean + dot(kernel, alpha))
            distances = [sum((a - b) ** 2 for a, b in zip(x, v)) for v in xs]
            nearest.append(F(sy[min(range(n), key=lambda i: (distances[i], i))]))
        output['splits'][name] = {
            'episode_ids': [r['episode']['episode_id'] for r in rows],
            'A_always': sum(int(r['success'][0]) for r in rows),
            'B_always': sum(int(r['success'][1]) for r in rows),
            'fixed_pair_oracle': sum(int(any(r['success'])) for r in rows),
            'A_only_success': sum(int(a and not b) for a, b in (r['success'] for r in rows)),
            'B_only_success': sum(int(b and not a) for a, b in (r['success'] for r in rows)),
            'both_fail': sum(int(not any(r['success'])) for r in rows),
            'constant': score(rows, [mean] * len(rows)),
            'nearest_fit': score(rows, nearest),
            'ridge': score(rows, ridge),
        }
    assert output['splits']['fit']['ridge']['squared_contrast_loss_sum'] + penalty == optimum
    print(json.dumps(serialize(output), indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
