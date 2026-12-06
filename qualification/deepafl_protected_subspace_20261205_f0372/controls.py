"""Independent tiny KKT comparisons and declared retention counterexamples."""
import numpy as np

import protected
from protected import kernels


def kkt(normal, rhs, constraint):
    if constraint.shape[0] == 0:
        return np.linalg.solve(normal, rhs)
    zeros = np.zeros((constraint.shape[0], constraint.shape[0]))
    system = np.block([[normal, constraint.T], [constraint, zeros]])
    vector = np.concatenate((rhs, np.zeros(constraint.shape[0])))
    return np.linalg.solve(system, vector)[:len(rhs)]


def run(rank_floor, tolerance):
    results, arrays = [], {}
    for seed in [101, 211]:
        rng = np.random.default_rng(seed)
        n, r, d, c = 9, 5, 7, 3
        f, residual, head = rng.normal(size=(n, r)), rng.normal(size=(n, c)), rng.normal(size=(d, c))
        q, _ = np.linalg.qr(rng.normal(size=(r, r)))
        for count in [0, 2, r]:
            p = q[:, :count].T.copy()
            layer = protected.residual_update(f, residual, head, 0.7, p, rank_floor)
            omega = kernels.materialize(layer)
            normal = np.kron(head @ head.T, f.T @ f) + 0.7 * np.eye(r * d)
            rhs = (f.T @ residual @ head.T).reshape(-1, order='F')
            reference = kkt(normal, rhs, np.kron(np.eye(d), p)).reshape(r, d, order='F')
            name = f'residual_seed{seed}_protected{count}'
            error = float(np.max(np.abs(omega - reference)))
            retained = float(np.max(np.abs(p @ omega), initial=0))
            results.append({'name': name, 'max_absolute': error,
                            'protected_increment_max_absolute': retained,
                            'pass': error <= tolerance and retained <= tolerance})
            for key, value in {'f': f, 'residual': residual, 'head': head, 'protection': p,
                               'omega': omega, 'kkt_omega': reference}.items():
                arrays[name + '_' + key] = value
        hidden, target = rng.normal(size=(n, d)), rng.normal(size=(n, c))
        q, _ = np.linalg.qr(rng.normal(size=(d, d)))
        for count in [0, 3, d]:
            p = q[:, :count].T.copy()
            actual, _ = protected.head_update(hidden, target, head, 1.3, p, rank_floor)
            normal = np.kron(np.eye(c), hidden.T @ hidden + 1.3 * np.eye(d))
            rhs = (hidden.T @ (target - hidden @ head)).reshape(-1, order='F')
            change = kkt(normal, rhs, np.kron(np.eye(c), p)).reshape(d, c, order='F')
            name = f'head_seed{seed}_protected{count}'
            error = float(np.max(np.abs(actual - head - change)))
            retained = float(np.max(np.abs(p @ (actual - head)), initial=0))
            results.append({'name': name, 'max_absolute': error,
                            'protected_increment_max_absolute': retained,
                            'pass': error <= tolerance and retained <= tolerance})
            for key, value in {'hidden': hidden, 'target': target, 'previous': head,
                               'protection': p, 'actual': actual, 'kkt_increment': change}.items():
                arrays[name + '_' + key] = value
    refusals = [
        ('ambiguous_rank', lambda: protected.null_basis(np.diag([1., 1e-16]), 2, rank_floor)),
        ('dependent_rows', lambda: protected.null_basis(np.array([[1., 0.], [1., 0.]]), 2, rank_floor)),
        ('nonfinite_protection', lambda: protected.null_basis(np.array([[np.nan, 0.]]), 2, rank_floor)),
        ('wrong_width', lambda: protected.null_basis(np.eye(2), 3, rank_floor)),
        ('wrong_dtype', lambda: protected.null_basis(np.eye(2, dtype=np.float32), 2, rank_floor)),
        ('invalid_floor', lambda: protected.null_basis(np.eye(2), 2, 0)),
        ('nonpositive_regularizer', lambda: protected.head_update(np.eye(2), np.ones((2, 1)),
           np.zeros((2, 1)), 0, np.zeros((0, 2)), rank_floor)),
        ('overflow', lambda: protected.residual_update(np.array([[1e200]]), np.ones((1, 1)),
           np.array([[1e200]]), 1., np.zeros((0, 1)), rank_floor)),
    ]
    for name, call in refusals:
        try:
            call()
            results.append({'name': name, 'pass': False, 'accepted': True})
        except (ValueError, FloatingPointError) as exc:
            results.append({'name': name, 'pass': True, 'refusal': str(exc)})
    p = np.array([[1., 0.]])
    old_head = np.array([[1.], [0.]])
    target = np.array([[0.], [1.]])
    unconstrained = kernels.ridge(np.eye(2), target, 1.)
    constrained, _ = protected.head_update(np.eye(2), target, old_head, 1., p, rank_floor)
    feature_retention_not_head = {'old_anchor_score': float((p @ old_head)[0, 0]),
        'unconstrained_refit_anchor_score': float((p @ unconstrained)[0, 0]),
        'constrained_edit_anchor_score': float((p @ constrained)[0, 0])}
    layer = protected.residual_update(np.array([[0., 1.]]), np.ones((1, 1)),
        np.ones((1, 1)), 1., p, rank_floor)
    omega = kernels.materialize(layer)
    finite_anchor_not_global = {'anchor_increment': float((p @ omega)[0, 0]),
        'unprotected_input_increment': float((np.array([[0., 1.]]) @ omega)[0, 0])}
    results.append({'name': 'retention_scope_counterexamples', 'pass':
        feature_retention_not_head == {'old_anchor_score': 1., 'unconstrained_refit_anchor_score': 0.,
                                      'constrained_edit_anchor_score': 1.}
        and abs(finite_anchor_not_global['anchor_increment']) <= tolerance
        and abs(finite_anchor_not_global['unprotected_input_increment'] - 0.5) <= tolerance})
    return {'checks': results, 'all_pass': all(row['pass'] for row in results),
            'feature_retention_not_head': feature_retention_not_head,
            'finite_anchor_not_global': finite_anchor_not_global}, arrays
