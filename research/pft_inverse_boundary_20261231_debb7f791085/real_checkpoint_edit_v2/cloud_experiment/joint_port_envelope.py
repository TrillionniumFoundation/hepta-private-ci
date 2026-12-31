"""Necessary budget envelopes for a frozen, anchored real GELU suffix.

The theorem is in real arithmetic. Evaluation here is ordinary float64, not
outward-rounded interval arithmetic, and is not a rejection of all FP32
executions. It applies to the declared four-row first-layer and final-row
ports, with a joint physical Frobenius budget.
"""
import math

import numpy as np
from scipy.special import ndtr


GELU_LIPSCHITZ_UPPER = 1.13
GELU_SECOND_DERIVATIVE_UPPER = .8


def _norm(value):
    return math.hypot(*np.asarray(value, dtype=np.float64).ravel())


def _finite(value, name):
    if np.iscomplexobj(value):
        raise ValueError(name + ' must be real')
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(name + ' must be finite')
    return result


def linear_box_ball_maximum(a, d, first_cap, final_cap, joint_cap):
    """Maximize a*x+d*y over nonnegative box intersected with a 2-D ball."""
    scalars = (a, d, first_cap, final_cap, joint_cap)
    if not all(math.isfinite(t) and t >= 0 for t in scalars):
        raise ValueError('Nonnegative finite coefficients and radii required')
    r = joint_cap
    if r == 0:
        return 0., (0., 0.)
    xcap, ycap = min(first_cap, r), min(final_cap, r)
    candidates = [(xcap, 0.), (0., ycap)]
    # Normalize the circle before squaring: r*r may underflow or overflow.
    def complement(fixed):
        ratio = fixed/r
        return r*math.sqrt(max(0., (1.-ratio)*(1.+ratio)))
    candidates.append((xcap, min(ycap, complement(xcap))))
    candidates.append((min(xcap, complement(ycap)), ycap))
    # hypot(a,d) can overflow even though every feasible objective is finite.
    scale = max(a, d)
    if scale:
        an, dn = a/scale, d/scale
        magnitude = math.hypot(an, dn)
        point = (r*(an/magnitude), r*(dn/magnitude))
        if point[0] <= xcap and point[1] <= ycap:
            candidates.append(point)
    values = [a*x+d*y for x, y in candidates]
    if not all(math.isfinite(v) for v in values):
        raise ValueError('Nonfinite budget envelope intermediate')
    index = int(np.argmax(values))
    return values[index], candidates[index]


def pair_envelope(input_y, input_k, preactivation_y, preactivation_k,
                  feature_y, feature_k, parent_output_row,
                  first_cap, final_cap, joint_cap):
    """Upper-bound the absolute change of one correct-versus-rival margin.

The anchored model changes the four editable GELU outputs by
g(a+E*u)-g(a), retains the other frozen features, and changes the final row
by v. Biases and the entire model prefix remain fixed. The bound allows
all four-row E, so it also covers any more restricted rank-two factor
increment satisfying the same effective-matrix norm conditions.
"""
    uy, uk, ay, ak, hy, hk, w = [
        _finite(value, name) for value, name in zip(
            (input_y, input_k, preactivation_y, preactivation_k,
             feature_y, feature_k, parent_output_row),
            ('input_y', 'input_k', 'preactivation_y', 'preactivation_k',
             'feature_y', 'feature_k', 'parent_output_row'))]
    if (uy.ndim != 1 or uk.shape != uy.shape or ay.shape != (4,) or ak.shape != (4,)
            or hy.ndim != 1 or hk.shape != hy.shape or w.shape != hy.shape
            or len(w) < 4):
        raise ValueError('Expected matching vectors and exactly four editable rows')
    if not all(math.isfinite(x) and x >= 0 for x in (first_cap, final_cap, joint_cap)):
        raise ValueError('Nonnegative finite physical radii required')
    L, M = GELU_LIPSCHITZ_UPPER, GELU_SECOND_DERIVATIVE_UPPER
    s = _norm(uy)+_norm(uk)
    d = _norm(hy-hk)
    a_lipschitz = L*_norm(w[:4])*s
    phi_y = np.exp(-.5*ay*ay)/math.sqrt(2.*math.pi)
    phi_k = np.exp(-.5*ak*ak)/math.sqrt(2.*math.pi)
    derivative_y, derivative_k = ndtr(ay)+ay*phi_y, ndtr(ak)+ak*phi_k
    sensitivity = np.outer(w[:4]*derivative_y, uy)-np.outer(w[:4]*derivative_k, uk)
    a_taylor = _norm(sensitivity)
    b_taylor = .5*M*float(np.max(np.abs(w[:4])))*(_norm(uy)**2+_norm(uk)**2)
    c_cross = L*s
    xmax, ymax = min(first_cap, joint_cap), min(final_cap, joint_cap)
    product_upper = min(xmax*ymax, .5*joint_cap*joint_cap)
    linear_lipschitz, allocation_lipschitz = linear_box_ball_maximum(
        a_lipschitz, d, first_cap, final_cap, joint_cap)
    linear_taylor, allocation_taylor = linear_box_ball_maximum(
        a_taylor, d, first_cap, final_cap, joint_cap)
    lipschitz_upper = linear_lipschitz+c_cross*product_upper
    taylor_upper = linear_taylor+b_taylor*xmax*xmax+c_cross*product_upper
    output = {
        'lipschitz_upper': lipschitz_upper,
        'local_taylor_upper': taylor_upper,
        'upper': min(lipschitz_upper, taylor_upper),
        'first_linear_coefficient': a_taylor,
        'first_lipschitz_coefficient': a_lipschitz,
        'first_quadratic_coefficient': b_taylor,
        'last_linear_coefficient': d,
        'joint_cross_coefficient': c_cross,
        'joint_cross_product_upper': product_upper,
        'linear_lipschitz_maximizer': list(allocation_lipschitz),
        'linear_taylor_maximizer': list(allocation_taylor),
        'floating_evaluation_is_outward_rounded': False,
        'scope': 'anchored real GELU suffix; four first-layer rows and one final row',
        'fp32_runtime_impossibility_proved': False,
    }
    numeric = [v for v in output.values() if isinstance(v, (float, int))]
    if not all(math.isfinite(v) for v in numeric):
        raise ValueError('Nonfinite budget envelope result')
    return output
