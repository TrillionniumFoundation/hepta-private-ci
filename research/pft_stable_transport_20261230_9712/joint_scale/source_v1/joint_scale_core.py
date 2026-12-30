"""One joint head/body candidate from a predeclared scalar upper envelope."""
from fractions import Fraction as F
import math
import numpy as np
import column_shift_core as base
from reference import one_row_construct as ref
from dyadic_norms import norm_upper, squared_norm_fraction, sqrt_upper
from joint_scale import minimize_envelope, objective


def rational_record(value):
    value = F(value)
    return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}


def choose_scale(k, cc, dd, z0, w, design_floor):
    r, t = k @ (cc-z0), k @ dd
    v = k @ np.ones(k.shape[1])
    k0 = np.maximum(0., np.max(design_floor-cc, axis=0))
    k1 = np.maximum(0., np.max(-dd, axis=0))
    aa = norm_upper(r)+norm_upper(v)*norm_upper(k0)
    bb = norm_upper(t)+norm_upper(v)*norm_upper(k1)
    epsilon = norm_upper(k)*sqrt_upper(F(z0.size))*F(1, 1 << 21)
    a, b, c = aa+epsilon, bb, squared_norm_fraction(w)
    solved = minimize_envelope(a, b, c, steps=128)
    scale = float(solved['head_scale'])
    if not math.isfinite(scale) or scale < 1:
        raise ArithmeticError('unrepresentable head scale')
    real_u, computed_u = 1/F(scale), 1./scale
    low = min(solved['u_lower'], real_u, F(computed_u))
    high = max(solved['u_upper'], real_u, F(computed_u))
    if low <= 0 or high > 1:
        raise ArithmeticError('rounded scale left the declared domain')
    rounded_gap = (2*b*b+6*c/low**4)*(high-low)**2/2
    exact = {'A': aa, 'B': bb, 'epsilon': epsilon, 'a': a, 'b': b, 'c': c,
             'real_inverse_of_stored_scale': real_u, 'binary64_u': F(computed_u),
             'upper_envelope_at_real_inverse': objective(real_u, a, b, c),
             'upper_envelope_at_binary64_u': objective(F(computed_u), a, b, c),
             'rounded_scale_envelope_gap_upper': rounded_gap}
    exact.update({name: value for name, value in solved.items() if isinstance(value, F)})
    record = {'head_scale_binary64': scale, 'u_binary64': computed_u,
              'scalar_bisections_completed': solved['steps'],
              'exact_rationals': {name: rational_record(value) for name, value in exact.items()},
              'body_cost_scale': 1, 'head_cost_scale': 1,
              'coefficient_scope': 'Exact norms of computed binary64 matrices; no exact SVD or inverse feasibility claim.',
              'optimized_objective': 'declared upper envelope only',
              'rigorous_total_floating_graph_bound': False}
    return scale, computed_u, record


def construct(h, z0, c, targets, w, design_floor=6., admission_floor=5.5):
    h, z0, c, targets, w = [ref.f64(x, n) for x, n in
        [(h, 'H'), (z0, 'Z0'), (c, 'fixed'), (targets, 'targets'), (w, 'head')]]
    if h.ndim != 3 or z0.ndim != 3 or z0.shape[:2] != h.shape[:2]:
        raise ValueError('group feature/preactivation shape mismatch')
    if c.shape != h.shape[:2] or targets.shape != c.shape or w.shape != (z0.shape[-1],):
        raise ValueError('fixed contribution/target/head shape mismatch')
    if design_floor != 6. or admission_floor != 5.5 or not w.size or np.any(w == 0):
        raise ValueError('fixed floors and nonzero selected coefficients required')
    g, q, width = h.shape
    hh, zz = h.reshape(-1, width), z0.reshape(g*q, -1)
    hu, hs, hvt = ref.factorize(hh)
    k = hvt.T @ (hu.T/hs[:, None])
    indicator = base.group_matrix(g, q)
    if not np.array_equal(indicator @ np.ones(g), np.ones(g*q)):
        raise ValueError('groups must cover every sample')
    design = k @ indicator
    gu, gs, gvt = np.linalg.svd(design, full_matrices=False)
    cutoff = np.finfo(float).eps*max(design.shape)*gs[0]
    if not np.isfinite(gs).all() or not np.all(gs > cutoff):
        raise ValueError('gauge_full_column_rank_guard_failed')
    def gauge(value):
        return gvt.T @ ((gu.T @ (-k @ value))/gs)
    v0, v1 = zz @ w, targets.reshape(-1)-c.reshape(-1)
    gamma0, gamma1 = gauge(v0), gauge(v1)
    q0, q1 = v0+indicator @ gamma0, v1+indicator @ gamma1
    square = float(squared_norm_fraction(w))
    if not math.isfinite(square) or square <= 0:
        raise ValueError('selected head square underflow/overflow')
    cc = zz-q0[:, None]*w[None, :]/square
    dd = q1[:, None]*w[None, :]/square
    scale, u, scalar = choose_scale(k, cc, dd, zz, w, design_floor)
    y0 = cc+u*dd
    kappa = np.maximum(0., design_floor-y0.min(axis=0))
    yy = y0+kappa[None, :]
    if not np.isfinite(yy).all() or not np.all(yy >= admission_floor):
        raise ArithmeticError('fixed admission floor failed; no correction or retry')
    zstar, bracket = ref.invert_positive(yy)
    delta = (k @ (zstar-zz)).T
    head_delta = (scale-1.)*w
    gamma = gamma1-scale*gamma0+scale*float(kappa @ w)
    surrogate = k @ (yy-zz)
    for value in [k, cc, dd, y0, yy, kappa, zstar, delta, head_delta, gamma]:
        if not np.isfinite(value).all():
            raise ArithmeticError('nonfinite joint candidate')
    arrays = {'K': k, 'H_singular_values': hs, 'KS_singular_values': gs,
              'Z0_selected': zz, 'fixed_contribution': c, 'targets': targets,
              'C': cc, 'D': dd, 'gamma0': gamma0, 'gamma1': gamma1,
              'final_gamma': gamma, 'Y0': y0, 'kappa': kappa, 'Y': yy,
              'Z_star': zstar, 'original_selected_head': w, **bracket}
    checks = {'selected_rows_count': int(w.size), 'scalar': scalar,
        'all_H_and_KS_singular_directions_used': True,
        'right_inverse_max_abs_residual': float(np.max(np.abs(hh @ k-np.eye(g*q)))),
        'gauge_stationarity_max_abs_residual': float(max(np.max(np.abs(design.T @ (k @ q0))), np.max(np.abs(design.T @ (k @ q1))))),
        'minimum_activation': float(yy.min()), 'design_floor': 6., 'admission_floor': 5.5,
        'design_floor_met_in_binary64': bool(np.all(yy >= design_floor)),
        'admission_floor_met_in_binary64': bool(np.all(yy >= admission_floor)),
        'activation_target_max_abs_residual': float(np.max(np.abs(yy @ (scale*w)+c.reshape(-1)-targets.reshape(-1)-indicator @ gamma))),
        'inverse_max_abs_residual': float(np.max(np.abs(ref.gelu(zstar)-yy))),
        'preactivation_max_abs_residual': float(np.max(np.abs(hh @ delta.T-(zstar-zz)))),
        'surrogate_body_squared': base.squared_norm(surrogate),
        'prestorage_body_update_squared': base.squared_norm(delta),
        'prestorage_head_update_squared': base.squared_norm(head_delta),
        'inverse_correction_squared': base.squared_norm(k @ (zstar-yy)),
        'global_joint_optimality_proved': False, 'actual_family_energy_minimized': False,
        'rigorous_interval_graph_bound': False, 'bisection_iterations': 64}
    return delta, head_delta, arrays, checks


def parameters(data, new_w1=None, new_w3=None):
    result = base.parameter_arrays(data, new_w1)
    if new_w3 is not None:
        if new_w3.shape != result['base_w3'].shape or new_w3.dtype != np.float32:
            raise ValueError('complete stored head shape/dtype mismatch')
        result['base_w3'] = new_w3.copy()
    return result


def parameter_binding(original, actual, expected_w1, expected_w3, selected):
    expected = dict(original, base_w1=expected_w1, base_w3=expected_w3)
    if set(actual) != set(base.PARAMETERS) or set(original) != set(base.PARAMETERS):
        raise ValueError('all ten scorer parameter buffers required')
    fields = {}
    for name in base.PARAMETERS:
        a, e = actual[name], expected[name]
        if a.shape != e.shape or a.dtype != np.float32:
            raise ValueError('parameter shape/dtype mismatch: '+name)
        fields[name] = {'shape': list(a.shape), 'dtype': str(a.dtype),
                        'original_sha256': ref.array_sha(original[name]),
                        'expected_sha256': ref.array_sha(e), 'actual_sha256': ref.array_sha(a),
                        'exact_expected_bytes': ref.array_sha(a) == ref.array_sha(e)}
    mask = np.ones(original['base_w3'].shape, dtype=bool)
    mask[selected] = False
    preserved = {name: bool(np.array_equal(actual[name][mask].view(np.uint32), original[name][mask].view(np.uint32)))
                 for name in ['base_w1', 'base_w3']}
    return {'fields': fields, 'all_fields_match_expected': all(x['exact_expected_bytes'] for x in fields.values()),
            'unselected_body_rows_bitwise_unchanged': preserved['base_w1'],
            'unselected_head_coefficients_bitwise_unchanged': preserved['base_w3'],
            'complete_scorer_parameter_buffer_scope': True, 'encoder_parameters_loaded_or_archived': False}


def physical_cost(data, w1, w3):
    body = np.asarray(w1, dtype=np.float64)-data['base_w1']
    head = np.asarray(w3, dtype=np.float64)-data['base_w3']
    bs, hs = base.squared_norm(body), base.squared_norm(head)
    return {'body_update_frobenius_norm': math.sqrt(bs), 'head_update_l2_norm': math.sqrt(hs),
            'body_update_squared': bs, 'head_update_squared': hs,
            'physical_joint_update_squared': bs+hs, 'physical_joint_update_norm': math.sqrt(bs+hs),
            'relative_body_to_original_full_body': math.sqrt(bs)/base.full_body_norm(data),
            'relative_head_to_original_full_head': math.sqrt(hs)/math.sqrt(base.squared_norm(data['head'])),
            'body_cost_scale': 1, 'head_cost_scale': 1, 'f64_display_not_interval_bound': True}
