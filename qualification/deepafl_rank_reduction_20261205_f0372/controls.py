"""Independent tiny direct solves, fail-closed inputs, and rank-cut counterexample."""
import json

import numpy as np

from kernels import certificate, dense_update, materialize, reduced_update


def run_controls(output):
    rng = np.random.default_rng(29019)
    cases = []
    f, residual, w = rng.normal(size=(7, 3)), rng.normal(size=(7, 2)), rng.normal(size=(4, 2))
    cases.append(('ordinary', f, residual, w, 0.7))
    cases.append(('zero_W', f, residual, np.zeros_like(w), 0.7))
    cases.append(('zero_F', np.zeros_like(f), residual, w, 0.7))
    cases.append(('zero_R', f, np.zeros_like(residual), w, 0.7))
    cases.append(('rank_deficient', np.array([[1., 2., 1.], [2., 4., 2.], [3., 6., 3.]]),
                  rng.normal(size=(3, 2)), np.array([[1., 0.], [1., 0.], [0., 0.], [0., 0.]]), 1.0))
    cases.append(('wide_output', rng.normal(size=(5, 3)), rng.normal(size=(5, 4)), rng.normal(size=(2, 4)), 1.0))
    cases.append(('repeated_singulars', rng.normal(size=(6, 3)), rng.normal(size=(6, 2)),
                  np.array([[1., 0.], [0., 1.], [0., 0.], [0., 0.]]), 1.0))
    cases.append(('noncontiguous', rng.normal(size=(10, 6))[::2, ::2],
                  rng.normal(size=(10, 6))[::2, ::2], rng.normal(size=(8, 6))[::2, ::2], 1.0))
    records, inputs = [], {}
    for name, f, residual, w, gamma in cases:
        a, c, d = f.T @ f, w @ w.T, f.T @ residual @ w.T
        direct = np.linalg.solve(np.kron(c, a) + gamma*np.eye(f.shape[1]*w.shape[0]),
                                 d.ravel(order='F')).reshape(f.shape[1], w.shape[0], order='F')
        record = {'name': name, 'gamma': gamma, 'solvers': {}}
        for arm, solve in [('dense', dense_update), ('reduced', reduced_update)]:
            layer = solve(f, residual, w, gamma)
            error = float(np.max(np.abs(materialize(layer)-direct)))
            record['solvers'][arm] = {'kronecker_max_absolute': error, 'pass': error <= 1e-10,
                                       'diagnostic': certificate(f, residual, w, gamma, layer)}
        for key, value in [('F', f), ('R', residual), ('W', w)]:
            inputs[name+'_'+key] = value
        records.append(record)
    invalids = []
    valid = cases[0][1:]
    for name in ['gamma_zero', 'gamma_negative', 'gamma_nan', 'gamma_infinity', 'F_nan', 'R_infinity', 'W_nan', 'wrong_shape', 'finite_overflow_154', 'finite_overflow_200']:
        f, residual, w, gamma = [x.copy() if isinstance(x, np.ndarray) else x for x in valid]
        if name == 'gamma_zero': gamma = 0.0
        elif name == 'gamma_negative': gamma = -1.0
        elif name == 'gamma_nan': gamma = float('nan')
        elif name == 'gamma_infinity': gamma = float('inf')
        elif name == 'F_nan': f[0, 0] = np.nan
        elif name == 'R_infinity': residual[0, 0] = np.inf
        elif name == 'W_nan': w[0, 0] = np.nan
        elif name == 'wrong_shape': w = w[:, :1]
        elif name.startswith('finite_overflow_'):
            magnitude = 1e154 if name.endswith('154') else 1e200
            f, residual, w, gamma = np.array([[magnitude]]), np.array([[1.]]), np.array([[magnitude]]), 1.0
        rejection = {}
        for arm, solve in [('dense', dense_update), ('reduced', reduced_update)]:
            try:
                solve(f, residual, w, gamma)
                rejection[arm] = {'rejected': False}
            except (ValueError, FloatingPointError) as exc:
                rejection[arm] = {'rejected': True, 'type': type(exc).__name__, 'message': str(exc)}
        invalids.append({'name': name, 'result': rejection})
    f, residual, w, gamma = np.array([[1e20]]), np.array([[0., 1.]]), np.diag([1., 1e-18]), 1.0
    exact_layer = reduced_update(f, residual, w, gamma)
    u, singulars, vt = np.linalg.svd(w, full_matrices=False)
    numeric_rank = int(np.linalg.matrix_rank(w))
    truncated_w = (u[:, :numeric_rank]*singulars[:numeric_rank]) @ vt[:numeric_rank]
    truncated = reduced_update(f, residual, truncated_w, gamma)
    full_omega, truncated_omega = materialize(exact_layer), materialize(truncated)
    def objective(omega):
        return float(np.sum((residual-f@omega@w)**2)+gamma*np.sum(omega**2))
    rank_cut = {'mathematical_rank': 2, 'numpy_default_numerical_rank': numeric_rank,
                'full_prediction': (f@full_omega@w).tolist(),
                'truncated_prediction': (f@truncated_omega@w).tolist(),
                'full_objective': objective(full_omega), 'truncated_objective': objective(truncated_omega),
                'note': 'Deliberate approximation negative; the proposed solver never makes this cutoff.'}
    for key, value in [('F', f), ('R', residual), ('W', w)]:
        inputs['rank_cut_'+key] = value
    report = {'ordinary_cases': records, 'invalid_inputs': invalids, 'rank_cut_negative': rank_cut,
              'ordinary_all_pass': all(s['pass'] for c in records for s in c['solvers'].values()),
              'invalid_all_rejected': all(s['rejected'] for c in invalids for s in c['result'].values()),
              'certificate_note': 'Float64 residual/gamma is a diagnostic; it is not an interval-certified error bound.'}
    np.savez_compressed(output / 'control_inputs.npz', **inputs)
    (output / 'controls.json').write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+'\n')
    return report
