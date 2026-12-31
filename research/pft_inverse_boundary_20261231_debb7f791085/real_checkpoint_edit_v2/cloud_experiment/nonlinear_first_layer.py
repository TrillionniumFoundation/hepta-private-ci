"""Construct one protected first-layer edit using scalar GELU inverses.

This is a restricted rank-two-compatible proposal, not an optimizer over all
first-layer edits. Bracketing failure is not an infeasibility conclusion.
Real checkpoint suffix replay and original profile gates remain mandatory.
"""
import math
import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr

from protected_row import Policy, protected_solve, protection_basis


def gelu(x):
    return x*ndtr(x)


def invert_one(a, weight, direction, change, radius):
    if not all(np.isfinite(x).all() for x in (a, weight, direction)) or not all(
            math.isfinite(x) for x in (change, radius)) or radius < 0:
        raise ValueError('Finite scalar inverse data and nonnegative radius required')
    if abs(change) <= 1e-12:
        return 0.0, {'status': 'ZERO_CHANGE', 'residual': abs(float(change))}
    initial = gelu(a)
    def residual(t):
        return float(weight @ (gelu(a+direction*t)-initial)-change)
    grid = np.linspace(-radius, radius, 65)
    values = [residual(t) for t in grid]
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite GELU inverse intermediate')
    roots = []
    for i, value in enumerate(values):
        if abs(value) <= 1e-10:
            roots.append((float(grid[i]), 'GRID_RESIDUAL'))
        if i and ((values[i-1] < 0 < value) or (value < 0 < values[i-1])):
            roots.append((float(brentq(residual, grid[i-1], grid[i], xtol=1e-12, rtol=1e-12)), 'SIGN_CHANGE_BRENTQ'))
    if not roots:
        return None, {'status': 'NO_BRACKET_FOUND_NOT_INFEASIBLE',
                      'best_grid_residual': float(min(map(abs, values))), 'radius': radius}
    root, root_method = min(roots, key=lambda item: abs(item[0]))
    return root, {'status': 'APPROXIMATE_REAL_ROOT', 'root_method': root_method,
                  'residual': abs(residual(root)), 'radius': radius}


def propose_first_layer(training_input, protection_input, preactivation,
                        parent_a, parent_b, output_row, requested_logit_change,
                        norm_cap, rank_relative=1e-12):
    """Keep B fixed, update A by an outer product, protect first-layer inputs.

All arrays are the actual frozen scorer.1 port: inputs [n,7,768], first four
preactivations [n,7,4], A [2,768], B [4,2]. Only construction targets are used.
"""
    raw = (training_input, protection_input, preactivation, parent_a, parent_b,
           output_row, requested_logit_change)
    if any(np.iscomplexobj(x) for x in raw):
        raise ValueError('Real port data are required')
    if np.asarray(parent_a).dtype != np.float32 or np.asarray(parent_b).dtype != np.float32:
        raise ValueError('Stored parent factors must be float32')
    values = [np.asarray(x, dtype=np.float64) for x in raw]
    if any(not np.isfinite(x).all() for x in values):
        raise ValueError('Finite source arrays are required')
    u, ku, a, pa, pb, row, change = values
    if u.ndim != 3 or u.shape[1:] != (7, 768) or ku.ndim != 3 or ku.shape[1:] != (7, 768):
        raise ValueError('Actual seven-choice first-layer input is required')
    if (a.shape != (u.shape[0], 7, 4) or pa.shape != (2, 768) or pb.shape != (4, 2)
            or row.shape != (768,) or change.shape != u.shape[:2]):
        raise ValueError('First-layer inverse dimensions differ')
    policy = Policy(0., rank_relative, 1e-5, 1e-5, norm_cap)
    h, k = u.reshape(-1, 768).T, ku.reshape(-1, 768).T
    left, singular, right = np.linalg.svd(pb, full_matrices=False)
    rank = int(np.sum(singular > rank_relative*(singular[0] if singular.size else 0)))
    projected = left[:, :rank] @ (left[:, :rank].T @ row[:4])
    length = math.hypot(*projected)
    audit = {'schema': 'pft.scalar-gelu-first-layer-proposal.v1', 'parent_B_rank': rank,
        'method': 'fixed B, common output direction, scalar GELU inversion, protected linear interpolation',
        'network_backpropagation': False, 'production_adopted': False,
        'full_model_executed': False, 'selection_complete': False}
    if length <= 1e-15:
        return {**audit, 'status': 'NO_SELECTED_DIRECTION', 'A_f32': None}
    direction = projected/length
    factor_direction = right[:rank].T @ ((left[:, :rank].T @ direction)/singular[:rank])
    q, basis_report = protection_basis(k, policy)
    radius = norm_cap*np.linalg.norm(q.T @ h, axis=0)
    roots, inverse_checks = [], []
    for point, delta, cap in zip(a.reshape(-1, 4), change.ravel(), radius):
        root, report = invert_one(point, row[:4], direction, float(delta), float(cap))
        roots.append(root); inverse_checks.append(report)
    audit.update(protection_basis=basis_report, scalar_inverse_checks=inverse_checks,
                 selected_direction=direction.tolist(), factor_direction=factor_direction.tolist())
    if any(x is None for x in roots):
        return {**audit, 'status': 'SOME_SCALAR_TARGETS_UNBRACKETED', 'A_f32': None}
    increment, solved = protected_solve(k, h, np.asarray(roots)[None, :], policy)
    with np.errstate(over='ignore', invalid='ignore'):
        candidate = (pa+factor_direction[:, None]*increment).astype(np.float32)
    delta_effective = pb @ (candidate.astype(float)-pa)
    effective_norm = math.hypot(*delta_effective.ravel())
    protection_change = delta_effective @ k
    actual_protection = float(np.max(np.abs(protection_change), initial=0.))
    # 1.13 exceeds the exact GELU global Lipschitz constant 1.128904145...
    # This numerical ideal-model bound is separate from actual FP32 replay.
    protected_logit_bound = float(1.13*np.max(
        np.abs(row[:4]) @ np.abs(protection_change), initial=0.))
    reconstructed = a.reshape(-1, 4)+(delta_effective @ h).T
    changes = (gelu(reconstructed)-gelu(a.reshape(-1, 4))) @ row[:4]
    write_error = float(np.max(np.abs(changes-change.ravel()), initial=0.))
    finite = bool(np.isfinite(candidate).all() and math.isfinite(effective_norm)
                  and math.isfinite(actual_protection) and math.isfinite(write_error)
                  and math.isfinite(protected_logit_bound))
    accepted = bool(finite and solved['accepted_float64_proposal'] and effective_norm <= norm_cap
                    and actual_protection <= 1e-5 and protected_logit_bound <= 1e-5
                    and write_error <= 1e-5)
    return {**audit, 'status': 'REAL_ARITHMETIC_CANDIDATE' if accepted else 'REJECTED_OR_UNRESOLVED',
        'A_f32': candidate, 'B_f32': np.array(parent_b, dtype=np.float32, copy=True),
        'linear_interpolation': solved,
        'stored_factor_effective_norm': effective_norm,
        'stored_factor_preactivation_protection_max_abs': actual_protection,
        'ideal_protected_logit_lipschitz_bound': protected_logit_bound,
        'stored_factor_ideal_logit_change_error': write_error,
        'accepted_ideal_port_only': accepted, 'actual_fp32_suffix_required': True}
