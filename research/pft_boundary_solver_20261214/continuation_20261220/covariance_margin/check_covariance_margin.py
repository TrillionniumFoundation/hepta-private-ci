"""Original-coordinate SLSQP and complete softmax checks of the covariance QP."""
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import LinearConstraint, minimize
from scipy.special import logsumexp

from covariance_margin import solve_covariance_margin


def independent(hidden, logits, targets, writable, protection, reference, penalty):
    d, k = hidden.shape[1], len(writable)
    lookup = {int(t): i for i, t in enumerate(writable)}
    rows, rhs = [], []
    for t, target in enumerate(targets):
        for rival in range(logits.shape[1]):
            if rival == target:
                continue
            row = np.zeros((d, k))
            row[:, lookup[int(target)]] = hidden[t]
            if rival in lookup:
                row[:, lookup[rival]] -= hidden[t]
            rows.append(row.reshape(-1, order="F"))
            rhs.append(logits[t, rival] - logits[t, target] + 1.0)
    full = np.asarray(rows)

    def objective(flat):
        u = flat.reshape(d, k, order="F")
        return 0.5 * np.sum(u * u) + penalty / (2 * len(reference)) * np.sum((reference @ u) ** 2)

    def derivative(flat):
        u = flat.reshape(d, k, order="F")
        return (u + penalty / len(reference) * reference.T @ (reference @ u)).reshape(-1, order="F")

    constraints = [LinearConstraint(full, rhs, np.inf)]
    if len(protection):
        constraints.append(LinearConstraint(np.kron(np.eye(k), protection), 0.0, 0.0))
    result = minimize(objective, np.zeros(d * k), jac=derivative, method="SLSQP",
                      constraints=constraints, options={"ftol": 1e-12, "maxiter": 3000})
    if not result.success or np.min(full @ result.x - rhs) < -1e-7:
        raise AssertionError(result.message)
    return result.x.reshape(d, k, order="F"), result.fun


def main():
    started = time.monotonic()
    records = []
    for seed in (721, 722, 723):
        rng = np.random.default_rng(seed)
        h, p, r = rng.normal(size=(2, 6)), rng.normal(size=(1, 6)), rng.normal(size=(7, 6))
        z, y, writable = rng.normal(size=(2, 5)), np.array([0, 1]), np.array([0, 1])
        parent_reference = rng.normal(size=(len(r), 5))
        old_lp = parent_reference - logsumexp(parent_reference, axis=1)[:, None]
        series = []
        for penalty in (0.0, 1.0, 10.0):
            u, result = solve_covariance_margin(h, z, y, writable, p, r, penalty)
            assert result['accepted'], result
            oracle, oracle_energy = independent(h, z, y, writable, p, r, penalty)
            difference = float(np.max(np.abs(u - oracle)))
            assert difference < 2e-6, difference
            assert abs(result['energy'] - oracle_energy) < 1e-7 * max(1, oracle_energy)
            assert np.max(np.abs(p @ u)) < 1e-8
            new_z = parent_reference.copy()
            new_z[:, writable] += r @ u
            new_lp = new_z - logsumexp(new_z, axis=1)[:, None]
            kl = float(np.mean(np.sum(np.exp(old_lp) * (old_lp - new_lp), axis=1)))
            assert -1e-13 <= kl <= result['reference_forward_kl_upper_bound'] + 1e-12
            series.append(result)
            records.append({'seed': seed, 'penalty': penalty, 'passed': True,
                            'maximum_original_coordinate_update_error': difference,
                            'energy_error': abs(result['energy'] - oracle_energy),
                            'full_vocabulary_forward_kl': kl,
                            'reference_forward_kl_upper_bound': result['reference_forward_kl_upper_bound']})
        for left, right in zip(series, series[1:]):
            assert left['reference_logit_mse'] + 1e-7 >= right['reference_logit_mse']
            assert left['euclidean_energy'] <= right['euclidean_energy'] + 1e-7
        records.append({'seed': seed, 'check': 'reference_distortion_parameter_energy_pareto', 'passed': True})
    result = {'schema': 'pft.covariance-margin-independent-oracle.v1', 'records': records,
              'passed': len(records), 'source_sha256': hashlib.sha256(Path('covariance_margin.py').read_bytes()).hexdigest(),
              'wall_seconds': time.monotonic() - started, 'real_model_forwards': 0}
    Path('CHECK_RESULTS.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'passed': len(records), 'wall_seconds': result['wall_seconds']}))


if __name__ == '__main__':
    main()
