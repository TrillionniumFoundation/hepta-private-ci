"""Compile one declared analytic target into a fixed positive exponential bank.

No fitting, candidate search, SVD, automatic differentiation or gradient
updates are used. This is not an unknown-knowledge extraction API.
"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import numpy as np

TOLERANCE = 1e-6
ANCHOR_TIME = .2
ANCHOR_ATOL = 1e-12
TRANSFER_RATE_TARGETS = (.1, 10.)
FACTOR_LOWER_BOUND = 1 - 61 * math.pi / (600 * math.e)
FROZEN_BANK_SHA256 = "f8e90262a2460675dff4d9310c072baa9af0772aa1abfcd855082ca7ecc20d10"


class CompilationRejected(ValueError):
    """The declared construction failed an actual floating-point gate."""


def frozen_bank_from_bytes(content):
    """Verify the declared byte identity before parsing its fixed F64 values."""
    if hashlib.sha256(content).hexdigest() != FROZEN_BANK_SHA256:
        raise ValueError("frozen bank SHA256 mismatch")
    bank = json.loads(content)
    return (np.asarray(bank["rates"], dtype=np.float64),
            np.asarray(bank["baseline_weights"], dtype=np.float64), bank)


def baseline_grid():
    """Recompute the real-grid formula for a separate numerical comparison."""
    strip = math.pi / 6
    h = 2 * math.pi * strip / math.log1p(8 / (math.cos(strip) * TOLERANCE))
    cutoff = math.log(16 * h / (math.pi * TOLERANCE * -math.expm1(-h)))
    n = max(0, math.ceil(cutoff / h) - 1)
    positions = np.arange(-n, n + 1, dtype=np.float64) * h
    rates = np.exp(2 * positions)
    e = np.exp(-np.abs(positions))
    raw = (2 * h / math.pi) * e / (1 + e * e)
    return rates, raw / raw.sum(), {
        "h": h, "N": n, "rho": 1., "raw_baseline_mass": float(raw.sum()),
        "construction": "lambda_j=exp(2*j*h); b_j=(2*h/pi)*exp(-abs(j*h))/(1+exp(-2*abs(j*h))); w=b/sum(b)",
    }


def density_ratio(rates):
    rates = np.asarray(rates, dtype=np.float64)
    if not np.isfinite(rates).all() or np.any(rates <= 0):
        raise ValueError("finite strictly positive rates required")
    # Equivalent to .05*pi*sqrt(lambda)*(1+lambda)*exp(-lambda)
    # *(1-2.2*lambda+.6*lambda**2), without inf*0 at large lambda.
    left, right = (11 - math.sqrt(61)) / 6, (11 + math.sqrt(61)) / 6
    d1, d2 = rates - left, rates - right
    with np.errstate(divide="ignore", under="ignore"):
        log_amplitude = (math.log(.03 * math.pi) + .5 * np.log(rates)
                         + np.log1p(rates) - rates
                         + np.log(np.abs(d1)) + np.log(np.abs(d2)))
        ratio = 1 + np.sign(d1) * np.sign(d2) * np.exp(log_amplitude)
    if not np.isfinite(ratio).all() or np.any(ratio <= 0):
        raise CompilationRejected("positive density ratio lost in F64")
    return ratio


def anchor_outputs(rates, weights):
    # Same two-row, column-vector convention as the old experiment.
    return (np.exp(-np.outer([0., ANCHOR_TIME], rates)) @ weights[:, None]).ravel()


def admit_candidate(rates, baseline_weights, candidate):
    if candidate.shape != baseline_weights.shape or not np.isfinite(candidate).all():
        raise CompilationRejected("finite candidate with original shape required")
    if np.any(candidate <= 0):
        raise CompilationRejected("candidate has nonpositive coefficients")
    before, after = anchor_outputs(rates, baseline_weights), anchor_outputs(rates, candidate)
    drift = after - before
    if not np.isfinite(after).all() or np.max(np.abs(drift)) > ANCHOR_ATOL:
        raise CompilationRejected("actual two-anchor gate failed")
    return {
        "admitted": True, "anchor_before": before.tolist(), "anchor_after": after.tolist(),
        "anchor_drift": drift.tolist(), "maximum_absolute_anchor_drift": float(np.max(np.abs(drift))),
        "anchor_atol": ANCHOR_ATOL, "actual_update_norm": float(np.linalg.norm(candidate - baseline_weights)),
        "minimum_weight": float(candidate.min()), "weight_sum": float(candidate.sum()),
        "constraints_evaluated_on": "materialized F64 weights and actual two-row anchor outputs",
    }


@dataclass(frozen=True)
class CompiledTarget:
    rates: np.ndarray
    weights: np.ndarray
    unanchored_weights: np.ndarray
    metadata: dict

    def evaluate(self, dates):
        dates = np.asarray(dates, dtype=np.float64)
        if not np.isfinite(dates).all() or np.any(dates < 0):
            raise ValueError("finite nonnegative dates required")
        with np.errstate(over="ignore", under="ignore"):
            design = np.exp(-np.outer(dates.ravel(), self.rates))
        values = (design @ self.weights[:, None]).reshape(dates.shape)
        return float(values) if dates.ndim == 0 else values


def compile_target(rates, baseline_weights):
    rates, baseline_weights = [np.array(v, dtype=np.float64, copy=True)
                               for v in (rates, baseline_weights)]
    expected_rates, expected_weights, _ = frozen_bank_from_bytes(
        Path(__file__).with_name("FROZEN_BANK.json").read_bytes())
    if not (np.array_equal(rates, expected_rates)
            and np.array_equal(baseline_weights, expected_weights)):
        raise ValueError("the declared frozen 151-rate baseline is required")
    _, _, geometry = baseline_grid()
    ratio = density_ratio(rates)
    unnormalized = baseline_weights * ratio
    mass = float(unnormalized.sum())
    if not math.isfinite(mass) or mass <= 0:
        raise CompilationRejected("invalid target normalization mass")
    unanchored = unnormalized / mass
    i, j = [int(np.argmin(np.abs(rates - target))) for target in TRANSFER_RATE_TARGETS]
    a = np.exp(-ANCHOR_TIME * rates)
    denominator = float(a[i] - a[j])
    if i == j or not math.isfinite(denominator) or denominator <= 0:
        raise CompilationRejected("fixed transfer has no positive anchor leverage")
    before = anchor_outputs(rates, baseline_weights)
    raw_anchor = anchor_outputs(rates, unanchored)
    eta = float((before[1] - raw_anchor[1]) / denominator)
    candidate = unanchored.copy()
    candidate[i] += eta
    candidate[j] -= eta
    constraints = admit_candidate(rates, baseline_weights, candidate)
    metadata = {
        "target": "erfcx(sqrt(t)) + .05*t*(t-.2)/(1+t)^3", "geometry": geometry,
        "input_identity": {"frozen_bank_sha256": FROZEN_BANK_SHA256,
                           "comparison": "exact array_equal against SHA256-bound JSON F64 values"},
        "normalization_mass_relative_to_old_baseline": mass,
        "factor_minimum_on_frozen_grid": float(ratio.min()),
        "real_arithmetic_factor_lower_bound": FACTOR_LOWER_BOUND,
        "transfer": {"selection_rule": "argmin(abs(rate-target)), first index on a tie; no error-based search",
                     "fixed_rate_targets": list(TRANSFER_RATE_TARGETS), "indices": [i, j],
                     "rates": [float(rates[i]), float(rates[j])], "denominator": denominator,
                     "eta": eta, "changes": [eta, -eta], "unanchored_anchor": raw_anchor.tolist(),
                     "weights_before": unanchored[[i, j]].tolist(), "weights_after": candidate[[i, j]].tolist(),
                     "maximum_real_arithmetic_kernel_change_bound": abs(eta)},
        "constraints": constraints, "fitting_calls": 0, "svd_calls": 0,
        "gradient_updates": 0, "candidate_searches": 0,
    }
    for array in (rates, candidate, unanchored):
        array.setflags(write=False)
    return CompiledTarget(rates, candidate, unanchored, metadata)
