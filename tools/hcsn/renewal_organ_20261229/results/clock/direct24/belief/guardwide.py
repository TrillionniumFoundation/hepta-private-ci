"""Finite-row checks for stored F32 weights consumed by a binary64 readout."""
from fractions import Fraction
import math

import numpy as np


def outward(value, direction):
    rounded = float(value)
    exact = Fraction.from_float(rounded)
    if (direction < 0 and exact > value) or (direction > 0 and exact < value):
        rounded = math.nextafter(rounded, -math.inf if direction < 0 else math.inf)
    return rounded


def score(field, design):
    values = np.asarray(design, dtype=np.float64) @ np.asarray(field, dtype=np.float64).T
    return values[..., 1] - values[..., 0]


def materialize(beta, rms):
    width = len(rms)
    if np.iscomplexobj(beta) or np.iscomplexobj(rms):
        raise ValueError("Real coefficients and scales required")
    b, scales = np.asarray(beta, dtype=np.float64), np.asarray(rms, dtype=np.float64)
    if b.shape != (width,) or scales.shape != (width,) or not np.isfinite(b).all() or not np.isfinite(scales).all() or np.any(scales <= 0):
        raise ValueError("Finite coefficients and positive named scales required")
    raw = b / scales
    with np.errstate(over="ignore", invalid="ignore"):
        field = np.array(np.stack((-.5 * raw, .5 * raw)), dtype="<f4")
    if field.shape != (2, width) or not np.isfinite(field).all():
        raise ValueError("Stored readout is not finite F32")
    if not np.array_equal(field[0], -field[1]):
        raise ValueError("Stored readout lost exact centering")
    field.flags.writeable = False
    return field


def certify(field, prior, design, signs, required, rms, budget):
    """Certify only these stored rows and the declared arithmetic model.

    Exact dyadic arithmetic handles F32 storage and the named RMS metric.
    Binary64 evaluation uses a conservative dot/subtraction forward error bound.
    This is not an enclosure of feature generation or unseen-task behavior.
    """
    width = len(rms)
    if any(np.iscomplexobj(value) for value in (field, prior, design, signs, required, rms)):
        raise ValueError("Real stored inputs required")
    if isinstance(budget, (bool, np.bool_)) or not math.isfinite(float(budget)) or budget <= 0:
        raise ValueError("Positive finite stored metric budget required")
    w, old = np.asarray(field), np.asarray(prior)
    h = np.asarray(design, dtype=np.float64)
    s, mu = np.asarray(signs), np.asarray(required, dtype=np.float64)
    scale = np.asarray(rms, dtype=np.float64)
    if (w.dtype != np.dtype("<f4") or old.dtype != np.dtype("<f4")
            or w.shape != (2, width) or old.shape != w.shape
            or h.ndim != 2 or h.shape[1] != width or s.shape != (len(h),)
            or mu.shape != s.shape or scale.shape != (width,)):
        raise ValueError("The stored two-output, fixed-width contract is required")
    if (not all(np.isfinite(a).all() for a in (w, old, h, mu, scale))
            or not np.isin(s, (-1, 1)).all() or np.any(mu < 0)
            or np.any(scale <= 0) or np.max(abs(h), initial=0.) > 1 + 2e-12):
        raise ValueError("Finite bounded features, binary signs and positive scales required")
    if not np.array_equal(w[0], -w[1]) or not np.array_equal(old[0], -old[1]):
        raise ValueError("Centered stored fields required")
    f = Fraction.from_float
    weights = [[f(float(value)) for value in row] for row in w]
    old_weights = [[f(float(value)) for value in row] for row in old]
    metric = sum(abs(f(float(scale[j])) * (
        weights[1][j] - weights[0][j] - old_weights[1][j] + old_weights[0][j]))
        for j in range(width))
    unit = Fraction(1, 2**53)
    count = 2 * h.shape[1] + 3
    gamma = count * unit / (1 - count * unit)
    underflow = Fraction(4 * h.shape[1] + 4, 2**1074)
    actual = score(w, h)
    lower, excess, errors, enclosed, passed = [], [], [], [], []
    for i, row in enumerate(h):
        values = [f(float(value)) for value in row]
        exact = sum(values[j] * (weights[1][j] - weights[0][j]) for j in range(width))
        magnitude = sum(abs(values[j] * weights[k][j]) for j in range(width) for k in (0, 1))
        error = gamma * magnitude + underflow
        signed_lower = int(s[i]) * exact - error
        lower.append(signed_lower)
        excess.append(signed_lower - f(float(mu[i])))
        errors.append(error)
        enclosed.append(abs(f(float(actual[i])) - exact) <= error)
        passed.append(signed_lower >= f(float(mu[i])))
    margin_pass = all(passed) and all(enclosed)
    norm_pass = metric <= f(float(budget))
    return dict(
        protected_rows=len(h), exact_stored_margin_pass=margin_pass,
        stored_metric_budget_pass=norm_pass,
        accepted=margin_pass and norm_pass,
        minimum_certified_signed_margin=outward(min(lower), -1) if lower else None,
        minimum_certified_excess=outward(min(excess), -1) if excess else None,
        maximum_readout_evaluation_error_bound=outward(max(errors), 1) if errors else 0.,
        stored_rms_coordinate_l1_update=outward(metric, 1),
        stored_metric_budget=float(budget),
        failed_margin_rows=[i for i, good in enumerate(passed) if not good],
        observed_readout_values_inside_error_bounds=all(enclosed),
        arithmetic_model="Finite stored F64 feature rows and promoted F32 weights; binary64 round-to-nearest dot/subtraction with no overflow and gradual underflow. Bound uses gamma_(2d+3) and (4d+4)*2^-1074. Feature generation is not enclosed.",
        unseen_task_retention_claimed=False)
