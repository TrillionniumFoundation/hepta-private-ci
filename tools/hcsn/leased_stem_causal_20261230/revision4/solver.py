"""Raw-coordinate ball-constrained ridge; exact check of stored F32 norm."""
from fractions import Fraction
import time
import numpy as np


def exact_square_sum(values):
    return sum((Fraction.from_float(float(x)) ** 2 for x in values), Fraction(0))


def fit(features, target, budgets, ridge_floor):
    wall, cpu = time.perf_counter(), time.process_time()
    mean, center = features[:, :-1].mean(0), float(target.mean())
    x, y = features[:, :-1] - mean, target - center
    u, singular, vt = np.linalg.svd(x, full_matrices=False)
    rhs, n = u.T @ y, len(target)
    candidates, diagnostics = [], []
    calls = 0

    def at(tau):
        nonlocal calls
        calls += 1
        return vt.T @ ((singular / (singular ** 2 + n * tau)) * rhs)

    for budget in budgets:
        tau, iterations = float(ridge_floor), 0
        weight = at(tau)
        if np.linalg.norm(weight) > budget:
            low, high = tau, max(1., 2 * tau)
            for _ in range(128):
                if np.linalg.norm(at(high)) <= budget:
                    break
                high *= 2
            else:
                raise ArithmeticError('failed to bracket physical norm multiplier')
            for _ in range(80):
                middle = (low + high) / 2
                if middle == low or middle == high:
                    break
                if np.linalg.norm(at(middle)) > budget:
                    low = middle
                else:
                    high = middle
                iterations += 1
            tau = high
            weight = at(tau)
        original = np.r_[weight, center - mean @ weight]
        stored = weight.astype(np.float32)
        if not np.isfinite(stored).all():
            raise ArithmeticError('nonfinite stored nonbias head')
        exact_limit = Fraction.from_float(float(budget)) ** 2
        corrections = 0
        while exact_square_sum(stored) > exact_limit:
            if corrections == 4:
                raise ArithmeticError('stored norm exceeded budget after corrections')
            stored = (stored.astype(float) * (1 - 2 ** -20)).astype(np.float32)
            corrections += 1
        result = np.r_[stored, np.float32(center - mean @ stored.astype(float))].astype(np.float32)
        if not np.isfinite(result).all():
            raise ArithmeticError('nonfinite stored constrained head')
        exact_norm = exact_square_sum(result[:-1])
        if exact_norm > exact_limit:
            raise AssertionError('exact stored norm check changed')
        actual = result.astype(float)
        stationarity = x.T @ (x @ weight - y) / n + tau * weight
        primal = float(np.mean((features @ actual - target) ** 2) + ridge_floor * np.dot(actual[:-1], actual[:-1]))
        dual = float(np.mean(y * y) - np.sum((singular * rhs) ** 2 /
                     (n * (singular ** 2 + n * tau))) - (tau - ridge_floor) * budget ** 2)
        if dual - primal > 1e-7 * (1 + abs(primal) + abs(dual)):
            raise ArithmeticError('numerical dual exceeds primal beyond tolerance')
        candidates.append(result)
        diagnostics.append(dict(norm_budget=float(budget), ridge_floor=float(ridge_floor), total_multiplier=tau,
            multiplier_bisections=iterations, storage_corrections=corrections,
            exact_nonbias_square_sum=dict(numerator=str(exact_norm.numerator), denominator=str(exact_norm.denominator)),
            exact_norm_within_budget=True, stored_nonbias_l2=float(np.sqrt(float(exact_norm))),
            stored_bias=float(result[-1]), pre_storage_stationarity_l2=float(np.linalg.norm(stationarity)),
            pre_storage_complementarity=float((tau - ridge_floor) * (np.dot(weight, weight) - budget ** 2)),
            numerical_primal=primal, numerical_dual=dual, numerical_duality_gap=primal-dual,
            coefficient_storage_l1=float(np.abs(actual-original).sum()),
            train_prediction_storage_drift=float(np.max(np.abs(features @ (actual-original)))),
            effective_regularized_condition=(float(singular[0]) ** 2 + n*tau) / (float(singular[-1]) ** 2 + n*tau),
            scope='Exact stored norm; KKT, duality and prediction drift are F64 diagnostics, not directed-rounding certificates'))
    return candidates, diagnostics, dict(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu,
        svd_calls=1, candidates=len(budgets), multiplier_vector_evaluations=calls,
        singular_values=singular.tolist(), train_mean=mean.tolist(), target_mean=center,
        numerical_rank=int(np.sum(singular > singular[0] * max(x.shape) * np.finfo(float).eps)),
        coordinate_metric='Unscaled original named feature coordinates; centering only; no division by training std')
