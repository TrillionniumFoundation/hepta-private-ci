"""Positive reciprocal boundary memory and frozen-feature readout proposals.

The kernel is a declared constitutive law, not a mechanically derived HCSN law.
Constructors use no learned data and no automatic differentiation. Error bounds
are real-arithmetic bounds; the qualification records floating-point residuals.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.special import erf, erfc


def _readonly(value):
    result = np.array(value, dtype=np.float64, copy=True)
    result.setflags(write=False)
    return result


@dataclass(frozen=True)
class PositiveMemory:
    rates: np.ndarray
    weights: np.ndarray
    profile: str
    uniform_error_bound: float | None = None

    def __post_init__(self):
        rates, weights = _readonly(self.rates), _readonly(self.weights)
        if rates.ndim != 1 or rates.shape != weights.shape or rates.size == 0:
            raise ValueError("nonempty, equally sized rate and weight vectors required")
        if not np.isfinite(rates).all() or not np.isfinite(weights).all():
            raise ValueError("finite rates and weights required")
        if np.any(rates <= 0) or np.any(weights <= 0):
            raise ValueError("strictly positive rates and weights required")
        if abs(float(weights.sum()) - 1.0) > 32 * np.finfo(float).eps:
            raise ValueError("weights must sum to one within the stated roundoff budget")
        object.__setattr__(self, "rates", rates)
        object.__setattr__(self, "weights", weights)

    @property
    def size(self):
        return self.rates.size

    def initial(self, value=0.0):
        if not math.isfinite(value):
            raise ValueError("finite initial boundary value required")
        return np.full(self.size, value, dtype=np.float64)

    def features(self, dates):
        """Unit-impulse states; dates may have arbitrary shape."""
        dates = np.asarray(dates, dtype=np.float64)
        if not np.isfinite(dates).all() or np.any(dates < 0):
            raise ValueError("finite nonnegative dates required")
        with np.errstate(over="ignore", under="ignore"):
            return np.exp(-dates[..., None] * self.rates)

    def kernel(self, dates):
        return self.features(dates) @ self.weights

    def output(self, state):
        state = np.asarray(state, dtype=np.float64)
        if state.shape[-1:] != (self.size,) or not np.isfinite(state).all():
            raise ValueError("finite state with the declared final dimension required")
        return state @ self.weights

    def step(self, state, dt, *, drive=0.0, impulse=0.0):
        """Exact ZOH drive over dt, followed by an endpoint impulse.

Each mode obeys dq=-rate*q*dt+drive*dt+dU. An impulse at the beginning
of the interval is represented in the input state, not the impulse argument.
"""
        state = np.asarray(state, dtype=np.float64)
        if state.shape != (self.size,) or not np.isfinite(state).all():
            raise ValueError("one finite state vector required")
        if not all(math.isfinite(v) for v in (dt, drive, impulse)) or dt < 0:
            raise ValueError("finite controls and a nonnegative duration required")
        with np.errstate(over="ignore", under="ignore"):
            exponent = -self.rates * dt
            decay = np.exp(exponent)
            gain = -np.expm1(exponent) / self.rates
            result = decay * state + gain * drive + impulse
        if not np.isfinite(result).all():
            raise ArithmeticError("state exceeds the selected floating-point range")
        return result

    def finite_horizon_gain(self, duration):
        """Integral of the impulse kernel over [0,duration], not unit DC gain."""
        if not math.isfinite(duration) or duration < 0:
            raise ValueError("finite nonnegative duration required")
        with np.errstate(over="ignore", under="ignore"):
            return float((-np.expm1(-self.rates * duration) / self.rates) @ self.weights)

    def lowpass_step(self, state, dt, *, value):
        """Separate unit-DC-gain law dq_j=rate_j*(value-q_j)dt.

Its impulse kernel is -r'(t), not r(t). It is useful when HCSN coupling
needs a bounded signal gain rather than the original reciprocal convolution.
"""
        state = np.asarray(state, dtype=np.float64)
        if state.shape != (self.size,) or not np.isfinite(state).all():
            raise ValueError("one finite state vector required")
        if not math.isfinite(dt) or dt < 0 or not math.isfinite(value):
            raise ValueError("finite value and nonnegative duration required")
        with np.errstate(over="ignore", under="ignore"):
            complement = -np.expm1(-self.rates * dt)
            decay = np.exp(-self.rates * dt)
            result = decay * state + complement * value
        if not np.isfinite(result).all():
            raise ArithmeticError("state exceeds the selected floating-point range")
        return result


def _rates(log_positions, rho):
    if not math.isfinite(rho) or rho <= 0:
        raise ValueError("positive finite rho required")
    with np.errstate(over="ignore", under="ignore"):
        rates = np.exp(2 * (np.asarray(log_positions) + math.log(rho)))
    if not np.isfinite(rates).all() or np.any(rates <= 0):
        raise ValueError("requested rho and mode range exceed F64 support")
    return rates


def from_tolerance(tolerance, *, rho=1.0, max_modes=4096):
    """Finite explicit uniform bound for exp(rho^2*t)*erfc(rho*sqrt(t)).

The log-grid uses a strip of half-width pi/6. Unlike the asymptotically
optimal windowed constructor, every constant in this bound is explicit.
"""
    if not math.isfinite(tolerance) or not 1e-12 <= tolerance <= 0.1:
        raise ValueError("this F64 profile supports tolerance in [1e-12, 0.1]")
    if type(max_modes) is not int or max_modes < 1:
        raise ValueError("a positive integer mode limit is required")
    strip = math.pi / 6
    h = 2 * math.pi * strip / math.log1p(8 / (math.cos(strip) * tolerance))
    cutoff = math.log(16 * h / (math.pi * tolerance * -math.expm1(-h)))
    n = max(0, math.ceil(cutoff / h) - 1)
    if 2 * n + 1 > max_modes:
        raise ValueError("requested precision exceeds the declared mode budget")
    x = np.arange(-n, n + 1, dtype=np.float64) * h
    e = np.exp(-np.abs(x))
    weights = (2 * h / math.pi) * e / (1 + e * e)
    weights /= weights.sum()
    trapezoid = 2 / (math.cos(strip) * math.expm1(2 * math.pi * strip / h))
    tail = (4 * h / math.pi) * math.exp(-(n + 1) * h) / -math.expm1(-h)
    bound = 2 * (trapezoid + tail)
    return PositiveMemory(_rates(x, rho), weights, "explicit-uniform-log-grid-v1", bound)


def from_window_parameter(A, *, rho=1.0, max_modes=4096):
    """Implement theta-theory M5 positive windows at an explicit A.

The source establishes an asymptotic O(exp(-A)) bound with unspecified
constant. This constructor therefore reports no certified finite tolerance.
"""
    if not math.isfinite(A) or not 2 <= A <= 64:
        raise ValueError("this F64 profile supports A in [2, 64]")
    if type(max_modes) is not int or max_modes < 1:
        raise ValueError("a positive integer mode limit is required")
    blocks = math.ceil(2 * A ** 0.25)
    terms = {}
    for j in range(blocks):
        left, right = A * (2 * j - blocks) / blocks, A * (2 * j + 2 - blocks) / blocks
        minimum = max(left, -right, 0.0)
        h = math.pi ** 2 / (2 * (A - minimum + 3 * math.log(A)))
        first = math.ceil(max(-A, left - math.sqrt(2 * A)) / h)
        last = math.floor(min(A, right + math.sqrt(2 * A)) / h)
        for i in range(first, last + 1):
            x = i * h
            if x <= left:
                window = (erfc(left - x) - erfc(right - x)) / 2
            elif x >= right:
                window = (erfc(x - right) - erfc(x - left)) / 2
            else:
                window = (erf(right - x) + erf(x - left)) / 2
            weight = h * window / (math.pi * math.cosh(x))
            if not weight > 0:
                raise ArithmeticError("positive window lost in F64 evaluation")
            terms[x] = terms.get(x, 0.0) + weight
    if len(terms) > max_modes:
        raise ValueError("window construction exceeds the declared mode budget")
    x = np.array(sorted(terms))
    weights = np.array([terms[v] for v in x])
    weights /= weights.sum()
    return PositiveMemory(_rates(x, rho), weights, "theta-M5-windowed-v1")


def preserved_readout_proposal(theta, edit_design, targets, retained_design, *,
                               ridge=0.0, rank_rtol=1e-11, feasibility_tolerance=1e-8,
                               retention_tolerance=1e-10, max_update_norm=10.0):
    """Propose a local readout update under frozen feature coordinates.

Returns a new array and diagnostics; it neither activates a model nor changes
the memory law. The update-norm and retention gates use the materialized F64
candidate, including rounding in theta + delta. Callers must separately
evaluate actual task/retention quality beyond the supplied retained rows.
"""
    theta, x, y, k = [np.asarray(v, dtype=np.float64) for v in
                       (theta, edit_design, targets, retained_design)]
    if theta.ndim != 2 or x.ndim != 2 or y.ndim != 2 or k.ndim != 2:
        raise ValueError("all inputs must be matrices")
    if x.shape[1] != theta.shape[0] or k.shape[1] != theta.shape[0]:
        raise ValueError("feature dimensions differ")
    if y.shape != (x.shape[0], theta.shape[1]) or len(x) == 0:
        raise ValueError("nonempty matching edit targets required")
    if not all(np.isfinite(v).all() for v in (theta, x, y, k)):
        raise ValueError("finite inputs required")
    if not all(math.isfinite(v) and v >= 0 for v in (ridge, feasibility_tolerance)):
        raise ValueError("nonnegative finite ridge and tolerance required")
    if not math.isfinite(rank_rtol) or not 0 < rank_rtol < 1:
        raise ValueError("rank tolerance must be strictly between zero and one")
    if not math.isfinite(retention_tolerance) or retention_tolerance < 0:
        raise ValueError("finite nonnegative retention tolerance required")
    if not math.isfinite(max_update_norm) or max_update_norm <= 0:
        raise ValueError("finite positive update norm budget required")
    if len(k):
        _, singular, vt = np.linalg.svd(k, full_matrices=len(k) < k.shape[1])
        rank = int(np.sum(singular > rank_rtol * singular[0]))
        q = vt[rank:].T
    else:
        rank, q = 0, np.eye(theta.shape[0])
    def finite_norm(value, name):
        if not np.isfinite(value).all():
            raise ValueError(f"nonfinite {name}")
        with np.errstate(over="ignore", invalid="ignore"):
            norm = float(np.linalg.norm(value))
        if not math.isfinite(norm):
            raise ValueError(f"nonfinite {name} norm")
        return norm

    with np.errstate(over="ignore", invalid="ignore"):
        a, residual = x @ q, y - x @ theta
    if not np.isfinite(a).all():
        raise ValueError("nonfinite edit design in retained coordinates")
    residual_norm = finite_norm(residual, "edit residual before update")
    fitted = np.linalg.lstsq(a, residual, rcond=rank_rtol)[0]
    incompatible = finite_norm(a @ fitted - residual, "incompatible residual")
    budget = feasibility_tolerance * max(1.0, residual_norm)
    if not math.isfinite(budget):
        raise ValueError("nonfinite feasibility budget")
    if incompatible > budget:
        raise ValueError("target lies outside the numerically retained edit range")
    if ridge:
        fitted = np.linalg.lstsq(
            np.vstack((a, math.sqrt(ridge) * np.eye(q.shape[1]))),
            np.vstack((residual, np.zeros((q.shape[1], theta.shape[1])))),
            rcond=rank_rtol,
        )[0]
    with np.errstate(over="ignore", invalid="ignore"):
        delta = q @ fitted
        candidate = theta + delta
        actual_delta = candidate - theta
        retained_before, retained_after = k @ theta, k @ candidate
        actual_edit_residual = x @ candidate - y
    proposed_norm = finite_norm(delta, "proposed update")
    if not np.isfinite(candidate).all():
        raise ValueError("nonfinite materialized candidate")
    update_norm = finite_norm(actual_delta, "materialized update")
    if update_norm > max_update_norm:
        raise ValueError("materialized candidate exceeds the declared update norm budget")
    retained_norm = finite_norm(retained_before, "retained output before update")
    finite_norm(retained_after, "retained output after update")
    with np.errstate(over="ignore", invalid="ignore"):
        retained_difference = retained_after - retained_before
    leakage = finite_norm(retained_difference, "materialized retained-output difference")
    retention_budget = retention_tolerance * max(1.0, retained_norm)
    if not math.isfinite(retention_budget):
        raise ValueError("nonfinite retention budget")
    if leakage > retention_budget:
        raise ValueError("materialized candidate violates affine retention tolerance")
    edit_residual = finite_norm(actual_edit_residual, "materialized edit residual")
    metrics = {
        "retained_rank": rank, "free_dimensions": int(q.shape[1]),
        "incompatible_residual": incompatible,
        "affine_retention_error": leakage,
        "edit_residual": edit_residual,
        "update_norm": update_norm,
        "proposed_delta_norm": proposed_norm,
        "linearized_affine_retention_error": finite_norm(k @ delta, "linearized retention"),
        "constraints_evaluated_on": "materialized F64 candidate",
        "rank_rtol": rank_rtol, "ridge": ridge,
        "retention_tolerance": retention_tolerance, "max_update_norm": max_update_norm,
    }
    return candidate, metrics
