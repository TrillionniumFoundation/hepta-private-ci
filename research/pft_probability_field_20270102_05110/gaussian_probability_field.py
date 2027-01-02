"""Fixed-parent probability-field count updates; binary64 diagnostics, no gradient fit."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import numbers
import re

import numpy as np
from gaussian_decoupling_field import GaussianField, MAX_QUERY_TERMS

SCHEMA = "hepta.gaussian-probability-field-update.v1"
NUMERIC_PROFILE = "numpy-binary64-fixed-parent-probability-update-v1"
MAX_AXIS = 1024
MAX_ARRAY = 4_194_304
EXACT_MAX_COEFFICIENTS = 65_536
SIMPLEX_ATOL = 1e-12
MASS_RTOL = 1e-11
DIAGNOSTIC_ATOL = 1e-10
DIAGNOSTIC_RTOL = 1e-9
OUTPUT_SUM_ATOL = 5e-12


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _real(value, name):
    _require(not isinstance(value, (bool, np.bool_)) and isinstance(value, numbers.Real), name + ": real required")
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(name + ": not representable") from error
    _require(math.isfinite(result), name + ": finite required")
    _require(result != 0 or value == 0, name + ": nonzero scalar conversion underflow")
    return result


def _no_boolean(value):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError("boolean numeric input")
    if isinstance(value, np.ndarray):
        _require(value.dtype.kind != "b", "boolean numeric array")
    elif isinstance(value, (list, tuple)):
        for item in value:
            _no_boolean(item)


def _array(value, name, ndim):
    _no_boolean(value)
    raw = np.asarray(value)
    _require(raw.dtype.kind in "iuf" and raw.ndim == ndim and 0 < raw.size <= MAX_ARRAY, name + ": array domain")
    with np.errstate(over="ignore", invalid="ignore"):
        result = np.array(raw, dtype=np.float64, copy=True)
    _require(np.isfinite(result).all(), name + ": finite required")
    _require(not np.any((raw != 0) & (result == 0)), name + ": nonzero array conversion underflow")
    result.setflags(write=False)
    return result


def _sum(values, name):
    try:
        return _real(math.fsum(float(value) for value in values), name)
    except (OverflowError, ValueError) as error:
        raise ValueError(name + ": finite sum required") from error


def _tolerance(scale):
    return DIAGNOSTIC_ATOL + DIAGNOSTIC_RTOL * max(1.0, _real(scale, "diagnostic scale"))


def _probability_rows(value):
    b = _array(value, "probability readout", 2)
    _require(max(b.shape) <= MAX_AXIS and np.all(b > 0), "strictly positive bounded readout required")
    residual = float(np.max(np.abs(np.sum(b, axis=1) - 1.0)))
    _require(math.isfinite(residual) and residual <= SIMPLEX_ATOL, "readout row sum outside tolerance")
    return b, residual


def _field(field):
    _require(isinstance(field, GaussianField), "GaussianField instance required")
    b, residual = _probability_rows(field.readout)
    _require(field.centers.shape[0] <= MAX_AXIS and field.centers.shape[1] <= MAX_AXIS, "field dimension budget")
    return b, residual


def _parent_id(field):
    return hashlib.sha256(field.to_json().encode()).hexdigest()


def _query(field, inputs):
    x = _array(inputs, "inputs", 2)
    n, d = x.shape
    k, v = field.readout.shape
    _require(d == field.centers.shape[1], "input state dimension mismatch")
    _require(n * k <= MAX_ARRAY and n * v <= MAX_ARRAY, "responsibility/output array budget")
    _require(n * k * d <= MAX_QUERY_TERMS, "base query work budget")
    return x


def _labels(values, n, v):
    _no_boolean(values)
    y = np.asarray(values)
    _require(y.ndim == 1 and y.shape == (n,) and y.dtype.kind in "iu", "integer labels required")
    _require(np.all(y >= 0) and np.all(y < v), "label range")
    return y.astype(np.int64, copy=True)


def _weights(values, n):
    weights = np.ones(n, dtype=np.float64) if values is None else _array(values, "sample weights", 1)
    _require(weights.shape == (n,) and np.all(weights >= 0), "weight shape/range")
    return weights, _sum(weights, "raw weight total")


def _gates(field, inputs, time=0.0):
    p = field.features(time, inputs)
    _require(np.isfinite(p).all() and np.all(p >= 0), "gate finite/nonnegative domain")
    error = float(np.max(np.abs(np.sum(p, axis=1) - 1.0)))
    _require(error <= SIMPLEX_ATOL, "gate row-sum residual")
    return p, error


def _posterior(p, b, y):
    joint = p * b[:, y].T
    _require(not np.any((p > 0) & (joint == 0)), "positive probability product underflow")
    likelihood = np.sum(joint, axis=1)
    _require(np.isfinite(likelihood).all() and np.all(likelihood > 0), "observed likelihood domain")
    responsibility = joint / likelihood[:, None]
    error = float(np.max(np.abs(np.sum(responsibility, axis=1) - 1.0)))
    _require(np.isfinite(responsibility).all() and error <= SIMPLEX_ATOL, "responsibility row-sum residual")
    return responsibility, likelihood, error


@dataclass(frozen=True)
class ProbabilityCounts:
    parent_sha256: str
    values: np.ndarray
    total_weight: float
    sample_rows: int

    def __post_init__(self):
        _require(type(self.parent_sha256) is str and re.fullmatch("[0-9a-f]{64}", self.parent_sha256), "parent count binding")
        values = _array(self.values, "raw counts", 2)
        _require(max(values.shape) <= MAX_AXIS and np.all(values >= 0), "count shape/range")
        total = _real(self.total_weight, "count raw weight")
        _require(total >= 0 and type(self.sample_rows) is int and 1 <= self.sample_rows <= 2**53, "count metadata domain")
        mass = _sum(values.ravel(), "count total")
        _require((total != 0 or mass == 0) and (total == 0 or mass > 0), "zero/nonzero count mass mismatch")
        _require(abs(mass - total) <= SIMPLEX_ATOL + MASS_RTOL * max(mass, total), "count mass residual")
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "total_weight", total)


def _packet(packet):
    _require(isinstance(packet, ProbabilityCounts), "ProbabilityCounts required")
    return ProbabilityCounts(packet.parent_sha256, packet.values, packet.total_weight, packet.sample_rows)


def responsibility_counts(field, inputs, labels, sample_weights=None):
    b, simplex = _field(field)
    x = _query(field, inputs)
    y = _labels(labels, len(x), b.shape[1])
    weights, total = _weights(sample_weights, len(x))
    p, gate_error = _gates(field, x)
    responsibility, likelihood, error = _posterior(p, b, y)
    weighted = weights[:, None] * responsibility
    _require(np.isfinite(weighted).all(), "weighted responsibility overflow")
    _require(not np.any((weights[:, None] > 0) & (responsibility > 0) & (weighted == 0)), "positive count contribution underflow")
    counts = np.zeros(b.shape, dtype=np.float64)
    np.add.at(counts.T, y, weighted)
    packet = ProbabilityCounts(_parent_id(field), counts, total, len(x))
    nll = _sum(-weights * np.log(likelihood), "parent weighted raw log-score")
    return packet, {
        "operation": "raw-fixed-parent-responsibility-counts", "sample_rows": len(x),
        "raw_weight_total": total, "parent_sha256": packet.parent_sha256,
        "simplex_max_abs": simplex, "gate_sum_max_abs": gate_error,
        "responsibility_sum_max_abs": error, "simplex_absolute_tolerance": SIMPLEX_ATOL,
        "count_mass_absolute_error": abs(_sum(counts.ravel(), "count mass") - total),
        "count_mass_relative_tolerance": MASS_RTOL, "weighted_parent_raw_log_score": nll,
        "zero_gate_entries": int(np.sum(p == 0)), "source_authenticated": False}


def merge_counts(packets):
    _require(type(packets) in (list, tuple) and 1 <= len(packets) <= MAX_AXIS, "bounded nonempty packet list required")
    items = [_packet(packet) for packet in packets]
    parent, shape = items[0].parent_sha256, items[0].values.shape
    _require(all(p.parent_sha256 == parent and p.values.shape == shape for p in items), "different parent or count shape")
    values = np.zeros(shape, dtype=np.float64)
    for item in items:
        values += item.values
    result = ProbabilityCounts(parent, values, _sum((p.total_weight for p in items), "merged weight"),
                               sum(p.sample_rows for p in items))
    return result, {"operation": "raw-count-addition", "shards": len(items),
                    "parent_sha256": parent, "sample_rows": result.sample_rows,
                    "raw_weight_total": result.total_weight, "local_normalization": False,
                    "source_authenticated": False}


def _surrogate(b0, b1, counts, retention):
    n = np.sum(counts, axis=1)
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        kappa = retention * n / (1.0 - retention)
        coefficient = n + kappa
        term10 = np.sum(b1 * (np.log(b1) - np.log(b0)), axis=1)
        term01 = np.sum(b0 * (np.log(b0) - np.log(b1)), axis=1)
        q0 = _sum((-counts * np.log(b0)).ravel(), "surrogate parent CE")
        q1 = _sum((-counts * np.log(b1)).ravel(), "surrogate candidate CE")
        forward = _sum(coefficient * term10, "forward readout log-ratio")
        reverse = _sum(kappa * term01, "reverse readout log-ratio")
        normal = counts + kappa[:, None] * b0 - coefficient[:, None] * b1
    _require(np.isfinite(coefficient).all() and np.isfinite(normal).all(), "surrogate finite domain")
    scale = max(1.0, abs(q0), abs(q1), abs(forward), abs(reverse), float(np.max(coefficient)))
    tolerance = _tolerance(scale)
    identity_error = q0 - q1 - reverse - forward
    normal_error = float(np.max(np.abs(normal)))
    _require(abs(identity_error) <= tolerance and normal_error <= tolerance, "surrogate residual outside tolerance")
    _require(forward >= -tolerance and reverse >= -tolerance, "readout log-ratio sign residual")
    return {"fixed_surrogate_ce_before": q0, "fixed_surrogate_ce_after": q1,
            "weighted_forward_readout_log_ratio": forward, "weighted_reverse_readout_log_ratio": reverse,
            "surrogate_identity_residual": identity_error, "surrogate_coefficient_stationarity_max_abs": normal_error,
            "diagnostic_scale": scale, "diagnostic_tolerance": tolerance,
            "diagnostic_absolute_tolerance": DIAGNOSTIC_ATOL, "diagnostic_relative_tolerance": DIAGNOSTIC_RTOL,
            "exact_kl_interpretation_requires_exact_simplex": True}


def update_from_counts(parent, packet, retention):
    b0, parent_error = _field(parent)
    packet = _packet(packet)
    c = _real(retention, "retention")
    _require(0 < c < 1, "retention must be strictly between zero and one")
    _require(packet.parent_sha256 == _parent_id(parent) and packet.values.shape == b0.shape, "count parent/shape mismatch")
    n = np.sum(packet.values, axis=1)
    _require(np.isfinite(n).all(), "row count overflow")
    active = n > 0
    b1 = np.array(b0, copy=True)
    retained = c * b0[active]
    _require(not np.any(retained == 0), "positive retained coefficient underflow")
    empirical = packet.values[active] / n[active, None]
    increment = (1.0 - c) * empirical
    _require(not np.any((packet.values[active] > 0) & (empirical == 0)), "positive count ratio underflow")
    _require(not np.any((empirical > 0) & (increment == 0)), "positive update contribution underflow")
    b1[active] = retained + increment
    b1, candidate_error = _probability_rows(b1)
    candidate = parent.with_readout(b1)
    gap = float(np.min(b1 - c * b0))
    _require(gap >= 0, "coefficient retention violation")
    report = _surrogate(b0, b1, packet.values, c)
    report.update(operation="closed-fixed-parent-probability-update", retention=c,
        parent_sha256=packet.parent_sha256, row_totals=n.tolist(),
        globally_zero_count_rows=int(np.sum(~active)), untouched_zero_rows=bool(np.array_equal(b1[~active], b0[~active])),
        parent_simplex_max_abs=parent_error, candidate_simplex_max_abs=candidate_error,
        simplex_absolute_tolerance=SIMPLEX_ATOL, minimum_coefficient_retention_gap=gap,
        source_authenticated=False, neural_backward_calls=0, gradient_optimizer_steps=0,
        one_step_global_mle_claim=False)
    return candidate, report


def fit_probability_readout(parent, inputs, labels, retention, sample_weights=None):
    c = _real(retention, "retention")
    _require(0 < c < 1, "retention must be strictly between zero and one")
    packet, count_report = responsibility_counts(parent, inputs, labels, sample_weights)
    candidate, update_report = update_from_counts(parent, packet, c)
    x = _query(parent, inputs)
    y = _labels(labels, len(x), parent.readout.shape[1])
    weights, total = _weights(sample_weights, len(x))
    p, _gate_error = _gates(parent, x)
    r0, likelihood0, error0 = _posterior(p, parent.readout, y)
    r1, likelihood1, error1 = _posterior(p, candidate.readout, y)
    l0 = _sum(-weights * np.log(likelihood0), "raw log-score before")
    l1 = _sum(-weights * np.log(likelihood1), "raw log-score after")
    terms = np.zeros_like(r0)
    positive = r0 > 0
    _require(np.all(r1[positive] > 0), "posterior support loss")
    terms[positive] = r0[positive] * (np.log(r0[positive]) - np.log(r1[positive]))
    posterior_kl = _sum(weights * np.sum(terms, axis=1), "posterior log-ratio")
    right = (update_report["weighted_forward_readout_log_ratio"]
             + update_report["weighted_reverse_readout_log_ratio"] + posterior_kl)
    residual = _real(l0 - l1 - right, "strong identity residual")
    scale = max(1.0, abs(l0), abs(l1), abs(right))
    tolerance = _tolerance(scale)
    _require(l1 - l0 <= tolerance and abs(residual) <= tolerance
             and posterior_kl >= -tolerance, "raw descent/identity residual")
    sums0, sums1 = np.sum(parent.readout, axis=1), np.sum(candidate.readout, axis=1)
    mass0, mass1 = p @ sums0, p @ sums1
    _require(np.all(mass0 > 0) and np.all(mass1 > 0)
             and np.isfinite(mass0).all() and np.isfinite(mass1).all(), "decoder mass domain")
    normalized0 = _sum(-weights * (np.log(likelihood0) - np.log(mass0)), "normalized decoder NLL before")
    normalized1 = _sum(-weights * (np.log(likelihood1) - np.log(mass1)), "normalized decoder NLL after")
    correction = math.log(float(np.min(sums0) / np.max(sums1)))
    lower_bound = _real(l0 - l1 + total * correction, "normalized gain lower bound")
    normalization_error = _real(lower_bound - (normalized0 - normalized1), "normalized gain bound residual")
    _require(normalization_error <= tolerance, "normalized decoder bound residual")
    return candidate, {
        "operation": "one-fixed-parent-probability-step", "counts": count_report, "update": update_report,
        "raw_weight_total": total, "zero_weight_noop": total == 0,
        "weighted_raw_log_score_before": l0, "weighted_raw_log_score_after": l1,
        "observed_raw_log_score_change": l1 - l0, "weighted_posterior_log_ratio": posterior_kl,
        "strong_kl_form_algebra_residual": residual,
        "weighted_normalized_decoder_nll_before": normalized0,
        "weighted_normalized_decoder_nll_after": normalized1,
        "mean_normalized_decoder_nll_before": normalized0 / total if total else None,
        "mean_normalized_decoder_nll_after": normalized1 / total if total else None,
        "normalization_log_correction_per_unit_weight": correction,
        "normalized_gain_lower_bound_numeric": lower_bound,
        "normalized_gain_bound_raw_source": "recomputed observed weighted parent/candidate raw log-scores",
        "diagnostic_prediction_recomputation_included": True,
        "normalized_gain_bound_residual": normalization_error,
        "responsibility_sum_before": error0, "responsibility_sum_after": error1,
        "diagnostic_scale": scale, "diagnostic_tolerance": tolerance,
        "diagnostic_absolute_tolerance": DIAGNOSTIC_ATOL, "diagnostic_relative_tolerance": DIAGNOSTIC_RTOL,
        "within_declared_numerical_tolerances": True, "exact_floating_em_monotonicity_claim": False,
        "normalization_is_diagnostic_only": True, "same_bsde_after_normalization_claim": False,
        "real_data_quality_evaluated": False}


def probability_outputs(field, time, inputs):
    _b, _simplex = _field(field)
    x = _query(field, inputs)
    z_entries = len(x) * field.readout.shape[1] * x.shape[1]
    _require(z_entries <= MAX_ARRAY, "probability Z array budget")
    probability = field.evaluate(time, x)["semantic_u"]
    z = field.noise_fields(time, x)["semantic_z"]
    _require(np.isfinite(probability).all() and np.all(probability > 0)
             and np.isfinite(z).all(), "probability output finite/positive domain")
    probability_error = float(np.max(np.abs(np.sum(probability, axis=1) - 1.0)))
    z_error = float(np.max(np.abs(np.sum(z, axis=1))))
    z_scale = max(1.0, float(np.max(np.abs(z))))
    _require(probability_error <= OUTPUT_SUM_ATOL and z_error <= _tolerance(z_scale), "probability/Z sum residual")
    return {"probabilities": probability, "probability_z": z,
            "diagnostics": {"probability_z_scalar_entries": z_entries, "probability_z_scalar_limit": MAX_ARRAY,
                "probability_sum_max_abs": probability_error, "probability_sum_tolerance": OUTPUT_SUM_ATOL,
                "z_sum_max_abs": z_error, "z_scale": z_scale, "z_sum_tolerance": _tolerance(z_scale),
                "posthoc_output_normalization": False, "strict_categorical_kernel_claim": False,
                "all_input_libm_proof": False}}


def exact_coefficient_retention_bound(parent, candidate):
    b0, _error0 = _field(parent)
    b1, _error1 = _field(candidate)
    _require(b0.shape == b1.shape and b0.size <= EXACT_MAX_COEFFICIENTS, "exact coefficient budget/shape")
    _require(np.array_equal(parent.centers, candidate.centers) and np.array_equal(parent.masses, candidate.masses)
        and all(getattr(parent, name) == getattr(candidate, name) for name in ("ell2", "sigma", "nu", "horizon")),
        "exact bound requires shared basis")
    ratio, minimum_parent_sum, maximum_candidate_sum = None, None, Fraction()
    for row0, row1 in zip(b0, b1):
        sum0, sum1 = Fraction(), Fraction()
        for value0, value1 in zip(row0, row1):
            a, b = Fraction.from_float(float(value0)), Fraction.from_float(float(value1))
            current = b / a
            ratio = current if ratio is None else min(ratio, current)
            sum0, sum1 = sum0 + a, sum1 + b
        minimum_parent_sum = sum0 if minimum_parent_sum is None else min(minimum_parent_sum, sum0)
        maximum_candidate_sum = max(maximum_candidate_sum, sum1)
    floor = min(Fraction(1), ratio * minimum_parent_sum / maximum_candidate_sum)
    _require(floor > 0, "positive exact floor required")
    encode = lambda value: {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    return {"operation": "exact-coefficient-conditional-bound", "coefficients_checked": int(b0.size),
        "minimum_coefficient_ratio": encode(ratio), "minimum_parent_row_sum": encode(minimum_parent_sum),
        "maximum_candidate_row_sum": encode(maximum_candidate_sum), "normalized_readout_floor": encode(floor),
        "rational_nll_degradation_upper_bound": encode((1 - floor) / floor),
        "scope": "ideal shared nonnegative gates with positive denominators and normalized readouts",
        "all_input_libm_proof": False, "blas_execution_proof": False, "same_bsde_after_normalization_claim": False}
