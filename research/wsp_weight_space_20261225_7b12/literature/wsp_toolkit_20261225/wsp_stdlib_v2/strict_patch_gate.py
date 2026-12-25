"""Exact stored-value checks for the declared small Hepta WSP tensor scope.

Static admissibility is separate from empirical quality and deployment authority.
NumPy SVD rank is diagnostic; requested algebraic rank uses dyadic rationals.
"""
from fractions import Fraction
import hashlib
import numpy as np

class ScopeUnsupported(ValueError): pass

def rational(x):
    return Fraction.from_float(float(x))

def encoded(q):
    return {'numerator': str(q.numerator), 'denominator': str(q.denominator)}

def squared_norm(array):
    return sum((rational(x) ** 2 for x in array.flat), Fraction(0))

def exact_rank(array, *, max_entries=8192, max_updates=200000):
    if array.size > max_entries or array.ndim not in (1, 2):
        raise ScopeUnsupported('exact rank scope exceeds declared small matrix limit')
    a = array.reshape(1, -1) if array.ndim == 1 else array
    rows = [[rational(x) for x in row] for row in a]
    m, n = a.shape
    rank = 0; updates = 0
    for j in range(n):
        pivot = next((i for i in range(rank, m) if rows[i][j]), None)
        if pivot is None: continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        for i in range(rank + 1, m):
            if not rows[i][j]: continue
            q = rows[i][j] / rows[rank][j]
            for k in range(j, n):
                updates += 1
                if updates > max_updates:
                    raise ScopeUnsupported('exact elimination update budget exhausted')
                rows[i][k] -= q * rows[rank][k]
        rank += 1
        if rank == m: break
    return rank

def check_patch(base, delta, *, max_l0, max_rank, budget_logic,
                max_relative_norm=None, allow_zero=False):
    """Check immutable-array values under an EXPLICIT all/any budget formula.

    This routine does not load or write production models, infer task semantics,
    grant native execution, or decide whether an edit improves model quality.
    """
    if budget_logic not in ('all_requested', 'any_requested'):
        raise ValueError('budget_logic must be explicit')
    if max_l0 is not None and (not isinstance(max_l0, Fraction) or not 0 <= max_l0 <= 1):
        raise ValueError('max_l0 must be an exact fraction in [0,1]')
    if max_rank is not None and (type(max_rank) is not int or max_rank < 0):
        raise ValueError('max_rank must be a nonnegative integer')
    if max_l0 is None and max_rank is None:
        raise ValueError('at least one rank/L0 budget is required')
    if max_relative_norm is not None and (not isinstance(max_relative_norm, Fraction) or max_relative_norm < 0):
        raise ValueError('relative norm must be an exact nonnegative fraction')
    errors = []; keys = sorted(delta)
    for name, arr in list(base.items()) + list(delta.items()):
        if not isinstance(arr, np.ndarray) or arr.dtype not in (np.dtype('float32'), np.dtype('float64')):
            errors.append('unsupported_dtype:' + name)
        elif not np.isfinite(arr).all(): errors.append('nonfinite:' + name)
    for name in keys:
        if name not in base: errors.append('unknown_key:' + name)
        elif delta[name].shape != base[name].shape: errors.append('shape_mismatch:' + name)
    if errors: return {'admissible': False, 'status': 'rejected', 'errors': errors}
    total = sum(arr.size for arr in base.values())
    nnz = sum(int(np.count_nonzero(arr)) for arr in delta.values())
    if total == 0: return {'admissible': False, 'status': 'rejected', 'errors': ['empty_base']}
    if nnz == 0 and not allow_zero: errors.append('zero_delta')
    ranks = {}
    try:
        for name, arr in delta.items(): ranks[name] = exact_rank(arr)
    except ScopeUnsupported as exc:
        return {'admissible': False, 'status': 'unsupported', 'errors': [str(exc)]}
    l0 = Fraction(nnz, total)
    checks = {}
    if max_l0 is not None: checks['l0'] = l0 <= max_l0
    if max_rank is not None: checks['rank'] = max(ranks.values(), default=0) <= max_rank
    budget_ok = all(checks.values()) if budget_logic == 'all_requested' else any(checks.values())
    base2 = sum((squared_norm(a) for a in base.values()), Fraction(0))
    delta2 = sum((squared_norm(a) for a in delta.values()), Fraction(0))
    norm_ok = None if max_relative_norm is None else delta2 <= max_relative_norm ** 2 * base2
    if not budget_ok: errors.append('rank_l0_budget')
    if norm_ok is False: errors.append('relative_norm_budget')
    return {'admissible': not errors, 'status': 'passed' if not errors else 'rejected',
        'errors': errors, 'budget_logic': budget_logic, 'checks': checks,
        'norm_ok': norm_ok, 'total_base_params': int(total), 'nnz': nnz,
        'l0_fraction_exact': encoded(l0), 'exact_ranks': ranks,
        'delta_squared_norm_exact': encoded(delta2), 'base_squared_norm_exact': encoded(base2),
        'quality_verified': False, 'execution_authorized_by_this_gate': False}
