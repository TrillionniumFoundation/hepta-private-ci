"""Prepared fixed-physics scalar boundaries with explicit numerical admission."""

from dataclasses import dataclass
import math
import sys

from scipy.special import lambertw


PHYSICS_FIELDS = ("drift", "diffusion", "discount", "refractory", "reset_level",
                  "reward_slope", "event_cost")
MINIMUM_RENEWAL_DENOMINATOR = 1e-8
CENTER_LIMIT = 20.0
ROOT_ATOL = 2e-13
ROOT_RTOL = 2e-13
DERIVATIVE_ATOL = 2e-13
DERIVATIVE_RTOL = 2e-13
NEWTON_STEPS = 8
BISECTION_STEPS = 96
BRACKET_EXPANSIONS = 8
SURPLUS_COEFFICIENTS = tuple((-1.0) ** degree / math.factorial(degree)
                             for degree in range(2, 13))


class DomainError(ValueError):
    """Numerical admission failed; attempted work remains available."""

    def __init__(self, message, *, work=None, fallback_reasons=()):
        super().__init__(message)
        self.work = None if work is None else dict(work)
        self.fallback_reasons = tuple(fallback_reasons)


@dataclass(frozen=True, slots=True)
class PreparedBoundary:
    """Immutable scalar geometry produced by prepare, with copied physics."""

    physics: tuple
    decay_rate: float
    refractory_discount: float
    renewal_gap: float
    reset_level: float
    drift_over_discount: float
    cost_term: float
    discriminant: float


def prepare(physics):
    """Copy seven physical scalars and compute fixed geometry once."""
    try:
        parameters = {name: float(physics[name]) for name in PHYSICS_FIELDS}
        if not all(math.isfinite(value) for value in parameters.values()):
            raise DomainError("Fixed physical parameters must be finite")
        if any(parameters[name] <= 0 for name in
               ("diffusion", "discount", "refractory", "reward_slope", "event_cost")):
            raise DomainError("Diffusion, discount, refractory, slope and cost must be positive")
        drift = parameters["drift"]
        discount = parameters["discount"]
        variance = parameters["diffusion"] * parameters["diffusion"]
        if not math.isfinite(variance) or variance <= 0:
            raise DomainError("Diffusion variance must be finite and positive")
        discriminant = math.sqrt(drift * drift + 2 * variance * discount)
        if not math.isfinite(discriminant) or discriminant <= 0:
            raise DomainError("Discriminant must be finite and positive")
        decay_rate = ((drift + discriminant) / variance if drift >= 0
                      else 2 * discount / (discriminant - drift))
        refractory_discount = math.exp(-discount * parameters["refractory"])
        renewal_gap = -math.expm1(-discount * parameters["refractory"])
        drift_over_discount = drift / discount
        cost_term = decay_rate * discount * parameters["event_cost"] / parameters["reward_slope"]
        if not all(math.isfinite(value) for value in
                   (decay_rate, refractory_discount, renewal_gap, drift_over_discount, cost_term)):
            raise DomainError("Fixed geometry exceeds the finite numerical domain")
        if not (decay_rate > 0 and 0 < refractory_discount < 1
                and renewal_gap >= MINIMUM_RENEWAL_DENOMINATOR):
            raise DomainError("Decay, discount or renewal gap leaves the admitted domain")
        return PreparedBoundary(tuple(parameters.items()), decay_rate, refractory_discount,
                                renewal_gap, parameters["reset_level"], drift_over_discount,
                                cost_term, discriminant)
    except DomainError:
        raise
    except (ArithmeticError, KeyError, TypeError, ValueError) as error:
        raise DomainError("Invalid fixed physics: " + str(error)) from error


def _surplus(root):
    if root >= 1e-4:
        return math.expm1(-root) + root
    series = 0.0
    for coefficient in reversed(SURPLUS_COEFFICIENTS):
        series = series * root + coefficient
    return root * root * series


def _derivative_diagnostics(prepared, root, scaled_residual):
    denominator = prepared.renewal_gap + prepared.refractory_discount * (
        -math.expm1(-max(root, 0.0)))
    derivative = prepared.renewal_gap / denominator
    derivative_error = 0.0
    if root >= 0:
        lower = max(root - scaled_residual, 0.0)
        lower_denominator = prepared.renewal_gap + prepared.refractory_discount * (-math.expm1(-lower))
        derivative_error = (prepared.renewal_gap / lower_denominator
                            * (prepared.refractory_discount * math.exp(-lower) / lower_denominator)
                            * scaled_residual)
    return denominator, derivative, derivative_error, DERIVATIVE_ATOL + DERIVATIVE_RTOL * abs(derivative)


def _positive_root(delta, prepared, work, diagnostics):
    renewal_gap = prepared.renewal_gap
    refractory_discount = prepared.refractory_discount

    def residual(root):
        work["root_function_evaluations"] += 1
        if not math.isfinite(root) or root < 0:
            raise DomainError("Root residual requires a finite nonnegative argument")
        value = math.fsum((renewal_gap * root, refractory_discount * _surplus(root), -delta))
        if not math.isfinite(value):
            raise DomainError("Nonfinite positive root residual")
        return value

    def admitted(root, value):
        scaled_residual = abs(value) / renewal_gap
        if scaled_residual > ROOT_ATOL + ROOT_RTOL * abs(root):
            return False
        denominator, derivative, derivative_error, derivative_tolerance = _derivative_diagnostics(
            prepared, root, scaled_residual)
        return math.isfinite(derivative_error) and derivative_error <= derivative_tolerance

    candidate = None
    lambert_offset = delta + refractory_discount
    argument = -refractory_discount * math.exp(-lambert_offset)
    work["lambertw_calls"] += 1
    try:
        principal = complex(lambertw(argument, k=0, tol=1e-13))
        if not math.isfinite(principal.real) or not math.isfinite(principal.imag):
            diagnostics["lambert_candidate_status"] = "nonfinite"
        elif principal.imag != 0.0:
            diagnostics["lambert_candidate_status"] = "nonreal"
        else:
            proposed = lambert_offset + principal.real
            if math.isfinite(proposed) and proposed >= 0:
                candidate = proposed
                diagnostics["lambert_candidate_status"] = "finite_real"
            else:
                diagnostics["lambert_candidate_status"] = "invalid_root_coordinate"
    except (ArithmeticError, RuntimeError, TypeError, ValueError) as error:
        diagnostics["lambert_candidate_status"] = "raised_" + type(error).__name__
    if candidate is not None:
        value = residual(candidate)
        if admitted(candidate, value):
            diagnostics["lambert_candidate_status"] = "accepted"
            return candidate, value, "lambert_candidate"
        diagnostics["lambert_candidate_status"] = "requires_correction"
    else:
        work["fallbacks"] = 1
        diagnostics["fallback_reasons"].append("lambert_" + diagnostics["lambert_candidate_status"])

    coefficient_sum = renewal_gap + refractory_discount
    lower = 0.0
    upper = min(delta / renewal_gap, (delta + refractory_discount) / coefficient_sum)
    if not math.isfinite(upper) or upper <= lower:
        raise DomainError("Cannot construct a finite positive root bracket")
    upper_value = residual(upper)
    for expansion in range(BRACKET_EXPANSIONS):
        if upper_value >= 0 or admitted(upper, upper_value):
            break
        upper = math.nextafter(upper, math.inf)
        work["bracket_expansions"] += 1
        upper_value = residual(upper)
    method = "safeguarded_fallback" if work["fallbacks"] else "lambert_corrected"
    if admitted(upper, upper_value):
        return upper, upper_value, method
    if upper_value < 0:
        raise DomainError("Computed upper endpoint does not bracket the root")
    if candidate is None or not lower < candidate < upper:
        candidate = delta / (0.5 * renewal_gap + math.sqrt(
            0.25 * renewal_gap * renewal_gap + 0.5 * refractory_discount * delta))
        if not math.isfinite(candidate) or not lower < candidate < upper:
            candidate = lower + 0.5 * (upper - lower)
        work["fallbacks"] = 1
        diagnostics["fallback_reasons"].append("replacement_initial_guess")
    value = residual(candidate)
    for iteration in range(NEWTON_STEPS + BISECTION_STEPS):
        if admitted(candidate, value):
            method = "safeguarded_fallback" if work["fallbacks"] else "lambert_corrected"
            return candidate, value, method
        if value < 0:
            lower = candidate
        else:
            upper = candidate
        following = None
        if iteration < NEWTON_STEPS:
            denominator = renewal_gap + refractory_discount * (-math.expm1(-candidate))
            proposed = candidate - value / denominator
            if math.isfinite(proposed) and lower < proposed < upper:
                following = proposed
                work["newton_steps"] += 1
        if following is None:
            following = lower + 0.5 * (upper - lower)
            work["bisection_steps"] += 1
            work["fallbacks"] = 1
            if "safeguarded_bisection" not in diagnostics["fallback_reasons"]:
                diagnostics["fallback_reasons"].append("safeguarded_bisection")
        if following == lower or following == upper or following == candidate:
            raise DomainError("Root correction stagnated before residual admission")
        candidate = following
        value = residual(candidate)
    if admitted(candidate, value):
        return candidate, value, "safeguarded_fallback"
    raise DomainError("Root correction budget exhausted before residual admission")


def evaluate(prepared, center):
    """Evaluate only the scalar boundary and its fixed-physics center derivative."""
    work = {"lambertw_calls": 0, "newton_steps": 0, "bisection_steps": 0,
            "bracket_expansions": 0, "root_function_evaluations": 0,
            "fallbacks": 0, "lambertw_internal_iterations": None}
    diagnostics = {"lambert_candidate_status": "not_called", "fallback_reasons": []}
    try:
        if not isinstance(prepared, PreparedBoundary):
            raise DomainError("evaluate requires geometry returned by prepare")
        center = float(center)
        if not math.isfinite(center) or abs(center) > CENTER_LIMIT:
            raise DomainError("Center must be finite with absolute value at most 20")
        relative_reset = prepared.reset_level - center + prepared.drift_over_discount
        gap_term = prepared.renewal_gap * (1 + prepared.decay_rate * relative_reset)
        delta = math.fsum((gap_term, prepared.cost_term))
        regime_band = 64.0 * sys.float_info.epsilon * max(1.0, abs(gap_term) + abs(prepared.cost_term))
        if not all(math.isfinite(value) for value in (relative_reset, gap_term, delta, regime_band)):
            raise DomainError("Center-dependent geometry is nonfinite")
        if delta <= 0:
            root = delta / prepared.renewal_gap
            work["root_function_evaluations"] += 1
            residual = prepared.renewal_gap * root - delta
            method = "analytic_cycle"
        else:
            root, residual, method = _positive_root(delta, prepared, work, diagnostics)
        root_tolerance = ROOT_ATOL + ROOT_RTOL * abs(root)
        scaled_residual = abs(residual) / prepared.renewal_gap
        denominator, derivative, derivative_error, derivative_tolerance = _derivative_diagnostics(
            prepared, root, scaled_residual)
        boundary = prepared.reset_level - root / prepared.decay_rate
        boundary_estimate = scaled_residual / prepared.decay_rate
        if (not all(math.isfinite(value) for value in
                    (root, residual, root_tolerance, scaled_residual, denominator,
                     boundary, derivative, boundary_estimate, derivative_error, derivative_tolerance))
                or denominator < MINIMUM_RENEWAL_DENOMINATOR
                or scaled_residual > root_tolerance or derivative_error > derivative_tolerance):
            raise DomainError("Boundary, derivative or residual failed numerical admission")
        return {"boundary": boundary, "center_derivative": derivative,
                "regime": "positive_gap" if delta > 0 else "immediate_cycle",
                "y": root, "delta": delta, "root_residual": residual,
                "scaled_root_residual": scaled_residual, "root_tolerance": root_tolerance,
                "residual_tolerance": prepared.renewal_gap * root_tolerance,
                "computed_boundary_error_estimate": boundary_estimate,
                "computed_center_derivative_error_estimate": derivative_error,
                "center_derivative_tolerance": derivative_tolerance,
                "renewal_denominator": denominator,
                "regime_uncertain": abs(delta) <= regime_band,
                "regime_uncertainty_band": regime_band, "method": method,
                **diagnostics, "work": work}
    except DomainError as error:
        if error.work is None:
            error.work = dict(work)
            error.fallback_reasons = tuple(diagnostics["fallback_reasons"])
        raise
    except (ArithmeticError, TypeError, ValueError) as error:
        raise DomainError("Boundary arithmetic exceeds the admitted domain: " + str(error),
                          work=work, fallback_reasons=diagnostics["fallback_reasons"]) from error
