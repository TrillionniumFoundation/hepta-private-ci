"""Two outer products from an already frozen finite-feature construction."""
from fractions import Fraction
import math
import numpy as np


def checked(value, shape, name):
    if not isinstance(value, np.ndarray) or value.dtype != np.float64:
        raise ValueError(name + ': binary64 array required')
    if value.shape != shape or not np.isfinite(value).all():
        raise ValueError(name + ': shape or finiteness')
    return value


def make_factors(k, z0, w, targets, fixed, gamma0, gamma1, kappa, u):
    if not isinstance(k, np.ndarray) or k.ndim != 2 or min(k.shape) < 1:
        raise ValueError('K shape')
    d, n = k.shape
    if not isinstance(targets, np.ndarray) or targets.ndim != 2:
        raise ValueError('target group shape')
    groups, choices = targets.shape
    if min(groups, choices) < 1 or groups * choices != n:
        raise ValueError('group coverage')
    if not isinstance(w, np.ndarray) or w.ndim != 1 or not w.size:
        raise ValueError('head shape')
    m = w.size
    arrays = [(k, (d, n), 'K'), (z0, (n, m), 'Z0'), (w, (m,), 'w'),
        (targets, (groups, choices), 'targets'), (fixed, targets.shape, 'fixed'),
        (gamma0, (groups,), 'gamma0'), (gamma1, (groups,), 'gamma1'),
        (kappa, (m,), 'kappa')]
    for value, shape, name in arrays:
        checked(value, shape, name)
    if type(u) is not float or not math.isfinite(u) or not 0 < u <= 1:
        raise ValueError('fixed u domain')
    if np.any(w == 0) or np.any(kappa < 0):
        raise ValueError('selected nonzero head / nonnegative shifts required')
    norm2 = sum((Fraction(float(x)) ** 2 for x in w), Fraction(0))
    denom = float(norm2)
    if not math.isfinite(denom) or denom <= 0:
        raise ValueError('head squared norm not representable')
    q0 = np.add(z0 @ w, np.repeat(gamma0, choices))
    q1 = np.add(np.subtract(targets, fixed).reshape(n), np.repeat(gamma1, choices))
    rhs = np.add(np.negative(q0), np.multiply(u, q1))
    a = np.divide(k @ rhs, denom)
    v = k @ np.ones(n, dtype=np.float64)
    left = np.column_stack([a, v])
    right = np.column_stack([w, kappa])
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        raise ValueError('nonfinite factors')
    return left, right, {'groups': groups, 'choices': choices,
        'feature_dimension': d, 'selected_rows': m,
        'factor_f64_scalars': int(left.size + right.size),
        'ideal_factor_rank_upper': 2, 'stored_delta_rank_claimed': False,
        'new_svd_calls': 0, 'new_scalar_optimization_calls': 0,
        'new_inverse_gelu_calls': 0, 'gradient_calls': 0}
