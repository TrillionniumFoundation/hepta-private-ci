"""Exact local reconstruction of H B_A from Q=H Sigma_A.

Research algebra: no value-field solver, trajectory, effect or owner authority.
The caller supplies exact rational tensors from one symmetric Hessian.
"""
from fractions import Fraction


class CurvatureContractError(ValueError):
    pass


def _fraction(x, label):
    if type(x) is not Fraction:
        raise CurvatureContractError(label + ': exact Fraction required')
    return x


def recover_action_curvature(*, n, active, posterior, sigma, delta, scaled_q,
                             posterior_second=None, inactive_cross=None):
    """Return H[:, A] in the caller's canonical active-column order.

    scaled_q[k,j] = Q[k,j] / sigma[active[j]]. Last state row is p.
    Inactive state coordinates are physical ages. If any active alpha is
    nonzero, posterior_second is H_pp and inactive_cross contains H_{eta,p}.
    Otherwise these extra channels must be absent: Q alone suffices.
    """
    if type(n) is not int or not 1 <= n <= 4:
        raise CurvatureContractError('n outside frozen research envelope')
    if type(active) is not tuple or any(type(i) is not int for i in active):
        raise CurvatureContractError('active identities')
    if active != tuple(sorted(set(active))) or any(i < 0 or i >= n for i in active):
        raise CurvatureContractError('canonical active identities')
    p = _fraction(posterior, 'posterior')
    if not 0 <= p <= 1:
        raise CurvatureContractError('posterior domain')
    if type(sigma) is not tuple or type(delta) is not tuple or len(sigma) != n or len(delta) != n:
        raise CurvatureContractError('physical shape')
    for s in sigma:
        if _fraction(s, 'sigma') <= 0:
            raise CurvatureContractError('positive physical sigma required')
    for drift in delta:
        _fraction(drift, 'delta')
    if type(scaled_q) is not tuple or len(scaled_q) != n + 1:
        raise CurvatureContractError('scaled Q row shape')
    for row in scaled_q:
        if type(row) is not tuple or len(row) != len(active):
            raise CurvatureContractError('scaled Q column shape')
        for value in row:
            _fraction(value, 'scaled Q')
    alpha = tuple(p * (1 - p) * delta[i] / (sigma[i] * sigma[i]) for i in active)
    informative = any(alpha)
    if informative:
        hpp = _fraction(posterior_second, 'posterior second derivative')
        inactive = tuple(i for i in range(n) if i not in active)
        if type(inactive_cross) is not tuple or len(inactive_cross) != len(inactive):
            raise CurvatureContractError('inactive posterior cross shape')
        hp = [None] * n + [hpp]
        for i, value in zip(inactive, inactive_cross):
            hp[i] = _fraction(value, 'inactive posterior cross')
        for j, i in enumerate(active):
            hp[i] = scaled_q[n][j] + alpha[j] * hpp
        result = tuple(tuple(scaled_q[k][j] + alpha[j] * hp[k]
                             for j in range(len(active))) for k in range(n + 1))
    else:
        if posterior_second is not None or inactive_cross is not None:
            raise CurvatureContractError('unneeded posterior channels must be absent')
        result = scaled_q
    for j, i in enumerate(active):
        for l, k in enumerate(active):
            if result[i][l] != result[k][j]:
                raise CurvatureContractError('inconsistent symmetric Hessian projection')
    return result


def action_drift_correction(action_curvature, action_delta):
    """Multiply the reconstructed H B_A by the actual-minus-nominal action."""
    if type(action_delta) is not tuple:
        raise CurvatureContractError('action delta shape')
    for value in action_delta:
        _fraction(value, 'action delta')
    if type(action_curvature) is not tuple or not action_curvature:
        raise CurvatureContractError('action curvature rows')
    out = []
    for row in action_curvature:
        if type(row) is not tuple or len(row) != len(action_delta):
            raise CurvatureContractError('action curvature shape')
        for value in row:
            _fraction(value, 'action curvature')
        out.append(sum((x * y for x, y in zip(row, action_delta)), Fraction()))
    return tuple(out)
