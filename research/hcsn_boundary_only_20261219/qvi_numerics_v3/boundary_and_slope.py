"""Outward QVI values with independently requested center-derivative accuracy.

The v2 arithmetic/geometry is pinned and unchanged. This reference solver
continues root refinement until BOTH returned binary64 values have bounded
errors. Accurate boundary values alone do not control the derivative near a
small-epsilon seam. This module does not differentiate its Decimal program.
"""

from decimal import Decimal, DecimalException
import hashlib
import importlib.util
import math
from pathlib import Path
import time


ENGINE_SHA256 = "7328d93f7c8f4bb74f11666b9f389e527f3e82c21d77337971f1c600ef8f2145"
_path = Path(__file__).resolve().parent.parent / "qvi_numerics_v2/enclosed_boundary.py"
if hashlib.sha256(_path.read_bytes()).hexdigest() != ENGINE_SHA256:
    raise RuntimeError("The reviewed outward arithmetic source changed")
_spec = importlib.util.spec_from_file_location("_hcsn_slope_interval_engine", _path)
engine = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(engine)
DomainError, PrecisionUnavailable = engine.DomainError, engine.PrecisionUnavailable


def represented(arithmetic, interval, absolute_tolerance, relative_tolerance):
    midpoint = arithmetic.near.divide(
        arithmetic.near.add(interval.low, interval.high), Decimal(2))
    value = float(midpoint)
    if not math.isfinite(value):
        return None
    error = interval - arithmetic.point(value)
    radius = max(error.low.copy_abs(), error.high.copy_abs())
    allowance = (arithmetic.point(absolute_tolerance)
                 + arithmetic.point(relative_tolerance) * arithmetic.point(abs(value)))
    return {"value": value, "error_upper": radius, "allowance_lower": allowance.low,
            "accepted": radius <= allowance.low}


def enclose_at_precision(physics, center, atol, rtol, datol, drtol,
                        precision, max_iterations):
    arithmetic = engine.Arithmetic(precision)
    H, lam, q, eps, delta = engine._geometry(arithmetic, physics, center)
    linear = delta / eps
    if delta.high <= 0:
        low, high = linear.low, linear.high
    else:
        low = linear.low if delta.low < 0 else delta.low
        high = min(linear.high, (delta + q).high)
    if low > high:
        raise PrecisionUnavailable("Analytic root interval is not ordered")
    initial, previous = [str(low), str(high)], None
    boundary_first_iteration = None
    for iteration in range(max_iterations + 1):
        root = arithmetic.interval(low, high)
        boundary = H - root / lam
        boundary_value = represented(arithmetic, boundary, atol, rtol)
        if boundary_value is not None and boundary_value["accepted"] and boundary_first_iteration is None:
            boundary_first_iteration = iteration
        positive = root.positive()
        denominator = eps + q * (1 - (-positive).exp())
        # All exact denominators are at least epsilon. This intersection is a
        # mathematical range bound, including when interval dependence widens it.
        denominator = arithmetic.interval(max(eps.low, denominator.low), denominator.high)
        derivative = eps / denominator
        derivative = arithmetic.interval(max(eps.low, derivative.low),
                                         min(Decimal(1), derivative.high))
        derivative_value = represented(arithmetic, derivative, datol, drtol)
        if (boundary_value is not None and derivative_value is not None
                and boundary_value["accepted"] and derivative_value["accepted"]):
            regime = ("positive_gap" if delta.low > 0 else
                      "immediate_cycle" if delta.high < 0 else "seam_enclosed")
            return {"boundary": boundary_value["value"],
                    "boundary_interval": boundary.strings(),
                    "absolute_error_upper": str(boundary_value["error_upper"]),
                    "requested_error_lower": str(boundary_value["allowance_lower"]),
                    "center_derivative": derivative_value["value"],
                    "center_derivative_interval": derivative.strings(),
                    "derivative_absolute_error_upper": str(derivative_value["error_upper"]),
                    "derivative_requested_error_lower": str(derivative_value["allowance_lower"]),
                    "root_interval": root.strings(), "initial_root_interval": initial,
                    "delta_interval": delta.strings(), "lambda_interval": lam.strings(),
                    "epsilon_interval": eps.strings(), "regime": regime,
                    "precision_digits": precision, "root_iterations": iteration,
                    "boundary_first_accepted_iteration": boundary_first_iteration,
                    "within_requested_tolerance": True,
                    "derivative_within_requested_tolerance": True}
        if iteration == max_iterations:
            break
        mid = arithmetic.near.divide(arithmetic.near.add(low, high), Decimal(2))
        if mid == low or mid == high:
            break
        residual = (eps * arithmetic.point(mid)
                    + q * engine._surplus(arithmetic.point(max(Decimal(0), mid))) - delta)
        if residual.high < 0:
            low = mid
        elif residual.low > 0:
            high = mid
        else:
            radius = arithmetic.up.divide(
                max(residual.low.copy_abs(), residual.high.copy_abs()), eps.low)
            low = max(low, arithmetic.down.subtract(mid, radius))
            high = min(high, arithmetic.up.add(mid, radius))
        now = (low, high)
        if now == previous:
            break
        previous = now
    raise PrecisionUnavailable("Joint boundary/derivative error exceeds the precision or iteration budget")


def boundary_map(physics, center, *, absolute_tolerance=1e-12,
                 relative_tolerance=1e-13, derivative_absolute_tolerance=1e-30,
                 derivative_relative_tolerance=1e-10, precisions=(64, 128, 256),
                 max_iterations=256):
    """Return B(c) and the ideal B'(c), each with its own full error enclosure.

    For each returned float v, its mathematical error is at most
    absolute_tolerance + relative_tolerance*abs(v), with the matching derivative
    tolerances for B'. Physical inputs denote their exact binary64 values.
    """
    physics, center, atol, rtol = engine._inputs(
        physics, center, absolute_tolerance, relative_tolerance)
    _, _, datol, drtol = engine._inputs(
        physics, center, derivative_absolute_tolerance, derivative_relative_tolerance)
    if (not isinstance(precisions, (tuple, list)) or not precisions
            or any(isinstance(p, bool) or not isinstance(p, int) or not 24 <= p <= 1024
                   for p in precisions) or list(precisions) != sorted(set(precisions))):
        raise DomainError("Precision levels must be strictly increasing integers in [24,1024]")
    if (isinstance(max_iterations, bool) or not isinstance(max_iterations, int)
            or not 1 <= max_iterations <= 4096):
        raise DomainError("Root iteration budget must be an integer in [1,4096]")
    started, attempts = time.perf_counter(), []
    for precision in precisions:
        try:
            result = enclose_at_precision(physics, center, atol, rtol, datol, drtol,
                                          precision, max_iterations)
            result.update({"attempts": attempts + [{"precision": precision, "accepted": True}],
                           "wall_seconds": time.perf_counter() - started,
                           "input_semantics": "Exact finite binary64 physical parameters and center",
                           "arithmetic_source_sha256": ENGINE_SHA256,
                           "scope": "Stationary scalar boundary and ideal center derivative; no uncertain-input or dynamic-gradient guarantee"})
            return result
        except (PrecisionUnavailable, DecimalException, OverflowError) as error:
            attempts.append({"precision": precision, "accepted": False,
                             "reason": type(error).__name__ + ": " + str(error)})
    raise PrecisionUnavailable("No joint enclosure within budget: " + repr(attempts))
