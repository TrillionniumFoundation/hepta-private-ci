"""Bounded floating proposal for Euclidean projection; never a quality authority."""
from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class Limits:
    max_dimension: int = 147
    max_constraints: int = 384920
    max_queries: int = 256
    max_updates: int = 1024
    primal_tolerance: float = 1e-11
    dual_tolerance: float = 1e-12
    rank_squared_relative: float = 1e-24
    condition_limit: float = 1e12


class DenseOracle:
    """Only for small synthetic problems; the real-state oracle is separate."""
    def __init__(self, matrix, bounds, dimension):
        self.matrix = np.asarray(matrix, dtype=np.float64).reshape(-1, dimension)
        self.bounds = np.asarray(bounds, dtype=np.float64)
        if self.bounds.shape != (len(self.matrix),):
            raise ValueError('constraint shape')
        if not np.isfinite(self.matrix).all() or not np.isfinite(self.bounds).all():
            raise ValueError('nonfinite constraints')
        self.dimension, self.count = dimension, len(self.bounds)

    def worst(self, point):
        if not self.count:
            return None, -math.inf
        violations = self.bounds - self.matrix @ point
        index = int(np.argmax(violations))
        return index, float(violations[index])

    def row(self, index):
        return self.matrix[index].copy(), float(self.bounds[index])


class NumericalStop(Exception):
    pass


def propose(reference, oracle, limits=Limits()):
    """Dual active-set steps with deterministic index ties and finite budgets.

    The returned point and nonnegative multipliers require an independent exact
    check. FLOAT_TOLERANCE_REACHED does not mean exact feasibility or optimality.
    No neural gradients, new data, or automatic retries are performed here.
    """
    d = np.asarray(reference, dtype=np.float64)
    n = len(d)
    if d.shape != (n,) or not 1 <= n <= limits.max_dimension:
        raise ValueError('dimension')
    if oracle.dimension != n or not 0 <= oracle.count <= limits.max_constraints:
        raise ValueError('oracle shape')
    if not np.isfinite(d).all():
        raise ValueError('nonfinite reference')
    x = d.copy()
    active, rows, multipliers = [], [], np.empty(0, dtype=np.float64)
    work = dict(queries=0, updates=0, row_fetches=0, qr_factorizations=0,
                singular_value_checks=0, linear_solves=0, full_steps=0,
                partial_steps=0, maximum_active_rows=0)
    trace = []

    def need(condition, message):
        if not condition:
            raise NumericalStop(message)

    def result(status):
        return dict(status=status, point=[float(v).hex() for v in x],
                    active_indices=active.copy(),
                    multipliers=[float(v).hex() for v in multipliers],
                    work=work.copy(), trace=trace,
                    exact_feasibility_claimed=False, model_quality_claimed=False)

    try:
        while work['queries'] < limits.max_queries:
            index, violation = oracle.worst(x)
            work['queries'] += 1
            need(index is None or math.isfinite(violation), 'NONFINITE_SEPARATION')
            if index is None or violation <= limits.primal_tolerance:
                return result('FLOAT_TOLERANCE_REACHED')
            need(index not in active, 'ACTIVE_CONSTRAINT_VIOLATION')
            a, beta = oracle.row(index)
            work['row_fetches'] += 1
            need(a.shape == (n,) and np.isfinite(a).all() and math.isfinite(beta),
                 'INVALID_ROW')
            norm_squared = float(a @ a)
            need(math.isfinite(norm_squared) and norm_squared > 0,
                 'ZERO_OR_NONFINITE_VIOLATING_ROW')
            new_multiplier = 0.0
            while True:
                need(work['updates'] < limits.max_updates, 'UPDATE_BUDGET')
                if active:
                    matrix = np.stack(rows, axis=0)
                    need(len(active) <= n, 'ACTIVE_RANK_BOUND')
                    q, r_matrix = np.linalg.qr(matrix.T, mode='reduced')
                    work['qr_factorizations'] += 1
                    singular_values = np.linalg.svd(r_matrix, compute_uv=False)
                    work['singular_value_checks'] += 1
                    need(singular_values[-1] > 0 and
                         singular_values[0] <= limits.condition_limit * singular_values[-1],
                         'ACTIVE_CONDITION_LIMIT')
                    projected = q.T @ a
                    r = np.linalg.solve(r_matrix, projected)
                    work['linear_solves'] += 1
                    z = a - q @ projected
                else:
                    r, z = np.empty(0, dtype=np.float64), a.copy()
                z_squared = float(z @ z)
                need(np.isfinite(r).all() and math.isfinite(z_squared), 'NONFINITE_DIRECTION')
                gap = float(beta - a @ x)
                need(math.isfinite(gap) and gap >= -limits.primal_tolerance,
                     'NEW_ROW_OVERSHOOT')
                independent = z_squared > limits.rank_squared_relative * norm_squared
                t2 = max(gap, 0.0) / z_squared if independent else math.inf
                ratios = [(float(multipliers[j] / r[j]), active[j], j)
                          for j in range(len(active)) if r[j] > 0]
                t1, _, drop = min(ratios) if ratios else (math.inf, -1, -1)
                need(t1 >= 0 and t2 >= 0, 'NEGATIVE_STEP')
                full_step = t2 < t1
                step = t2 if full_step else t1
                need(math.isfinite(step), 'NUMERICAL_STALL_NOT_INFEASIBILITY')
                x = x + step * z
                multipliers = multipliers - step * r
                new_multiplier += step
                need(np.isfinite(x).all() and np.isfinite(multipliers).all() and
                     math.isfinite(new_multiplier), 'NONFINITE_UPDATE')
                if len(multipliers):
                    threshold = limits.dual_tolerance * (1.0 + float(np.max(np.abs(multipliers))))
                    need(float(np.min(multipliers)) >= -threshold, 'NEGATIVE_DUAL')
                    multipliers = np.maximum(multipliers, 0.0)
                work['updates'] += 1
                trace.append(dict(query=work['queries'], row=index,
                                  step=float(step).hex(), full=full_step,
                                  removed=None if full_step else active[drop]))
                if full_step:
                    active.append(index)
                    rows.append(a.copy())
                    multipliers = np.append(multipliers, new_multiplier)
                    work['full_steps'] += 1
                    work['maximum_active_rows'] = max(work['maximum_active_rows'], len(active))
                    need(len(active) <= n, 'ACTIVE_RANK_BOUND')
                    x = d + np.stack(rows, axis=0).T @ multipliers
                    need(np.isfinite(x).all(), 'NONFINITE_STATIONARITY_REBUILD')
                    break
                need(drop >= 0, 'MISSING_DUAL_DROP')
                del active[drop]
                del rows[drop]
                multipliers = np.delete(multipliers, drop)
                work['partial_steps'] += 1
        return result('QUERY_BUDGET')
    except (NumericalStop, np.linalg.LinAlgError, FloatingPointError) as error:
        return result(str(error) if isinstance(error, NumericalStop) else 'NUMERICAL_LIBRARY_ERROR')
