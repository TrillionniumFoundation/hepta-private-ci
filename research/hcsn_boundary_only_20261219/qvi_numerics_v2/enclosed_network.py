"""All-roundoff residual validation of a stationary coupled QVI candidate.

The input arrays denote their exact finite binary64 values. This function does
not find or edit weights, optimize a candidate, or replay the old approximate
fixed-point solver. A contraction bound and outward scalar enclosures prove a
candidate error bound under the pinned Decimal arithmetic contract.
"""

from decimal import Decimal, DecimalException
import hashlib
import importlib.util
import math
from numbers import Real
from pathlib import Path
import time


SCALAR_SHA256 = "7328d93f7c8f4bb74f11666b9f389e527f3e82c21d77337971f1c600ef8f2145"
MAX_CELLS = 64
_SCALAR = None


class DomainError(ValueError):
    """Inputs or requested resource limits violate the declared API domain."""


def scalar_engine():
    global _SCALAR
    if _SCALAR is None:
        path = Path(__file__).resolve().with_name("enclosed_boundary.py")
        if hashlib.sha256(path.read_bytes()).hexdigest() != SCALAR_SHA256:
            raise DomainError("The independently reviewed scalar source identity changed")
        spec = importlib.util.spec_from_file_location("_qvi_enclosed_network_scalar", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _SCALAR = module
    return _SCALAR


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise DomainError(label + " must be a binary64-compatible real number")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as error:
        raise DomainError(label + " must be a binary64-compatible real number") from error
    if not math.isfinite(result):
        raise DomainError(label + " must be finite")
    return result


def _vector(value, count, label):
    try:
        if len(value) != count:
            raise DomainError(label + " has the wrong length")
        return [_number(v, label) for v in value]
    except TypeError as error:
        raise DomainError(label + " must be a vector") from error


def _request(physics, inputs, weights, bias, candidate, tolerance,
             precisions, max_iterations):
    engine = scalar_engine()
    if not isinstance(physics, (list, tuple)) or not 1 <= len(physics) <= MAX_CELLS:
        raise DomainError("One to 64 cell physics records are required")
    count = len(physics)
    tol = _number(tolerance, "absolute_tolerance")
    if tol <= 0:
        raise DomainError("The absolute tolerance must be positive")
    u = _vector(inputs, count, "inputs")
    beta = [0.] * count if bias is None else _vector(bias, count, "bias")
    b = _vector(candidate, count, "candidate")
    try:
        if len(weights) != count:
            raise DomainError("weights has the wrong row count")
        matrix = [_vector(row, count, "weights row") for row in weights]
    except TypeError as error:
        raise DomainError("weights must be a matrix") from error
    physical = []
    for supplied in physics:
        try:
            p = {key: _number(supplied[key], "physics." + key) for key in engine.PARAMETERS}
            p, _, _, _ = engine._inputs(p, 0., tol, 0.)
        except (KeyError, TypeError, ValueError) as error:
            raise DomainError("Invalid fixed physics: " + str(error)) from error
        physical.append(p)
    if (not isinstance(precisions, (list, tuple)) or not 1 <= len(precisions) <= 6
            or any(isinstance(p, bool) or not isinstance(p, int) or not 24 <= p <= 1024
                   for p in precisions)
            or list(precisions) != sorted(set(precisions))):
        raise DomainError("Use at most six increasing precision levels in [24,1024]")
    if (isinstance(max_iterations, bool) or not isinstance(max_iterations, int)
            or not 1 <= max_iterations <= 4096):
        raise DomainError("The scalar iteration budget must be an integer in [1,4096]")
    return {"physics": physical, "inputs": u, "weights": matrix, "bias": beta,
            "candidate": b, "absolute_tolerance": tol,
            "precisions": list(precisions), "max_iterations": max_iterations}


def _attempt(request, precision, counts):
    engine = scalar_engine()
    arithmetic = engine.Arithmetic(precision)
    point = arithmetic.point
    n = len(request["physics"])
    rows, centers = [], []
    for i in range(n):
        row = point(0)
        center = point(request["inputs"][i]) + point(request["bias"][i])
        for weight, value in zip(request["weights"][i], request["candidate"]):
            row = row + point(Decimal.from_float(weight).copy_abs())
            center = center + point(weight) * point(value)
        rows.append(row)
        centers.append(center)
    kappa_low = max(row.low for row in rows)
    kappa_high = max(row.high for row in rows)
    result = {"precision_digits": precision, "accepted": False,
              "center_intervals": [c.strings() for c in centers],
              "absolute_row_sum_intervals": [row.strings() for row in rows],
              "contraction_interval": [str(kappa_low), str(kappa_high)],
              "contraction_proved": bool(kappa_high < 1),
              "scalar_endpoints": [], "map_intervals": [], "residual_intervals": []}
    if kappa_high >= 1:
        result["reason"] = "A strict row-sum contraction was not established"
        return result
    gap = point(1) - point(kappa_high)
    budget = point(request["absolute_tolerance"]) * gap / point(8)
    result.update({"contraction_gap_lower": str(gap.low),
                   "scalar_absolute_error_budget": str(budget.low)})
    if gap.low <= 0 or budget.low <= 0:
        result["reason"] = "The positive residual budget could not be represented"
        return result
    maximum_residual = Decimal(0)
    for i, (physical, center) in enumerate(zip(request["physics"], centers)):
        endpoints = []
        result["scalar_endpoints"].append(endpoints)
        endpoint_values = [center.low] if center.low == center.high else [center.low, center.high]
        for endpoint in endpoint_values:
            counts["scalar_enclosure_calls"] += 1
            try:
                # This bypasses only the public float conversion. The exact
                # outward Decimal endpoint enters the reviewed interval engine.
                output = engine._enclose_at_precision(
                    physical, endpoint, budget.low, Decimal(0), precision,
                    request["max_iterations"])
            except (engine.PrecisionUnavailable, DecimalException, OverflowError) as error:
                counts["scalar_enclosure_calls_not_completed"] += 1
                result["reason"] = "Scalar enclosure unavailable: " + type(error).__name__ + ": " + str(error)
                result["failed_scalar_endpoint"] = {"cell": i, "exact_decimal_center": str(endpoint)}
                return result
            counts["completed_scalar_root_iterations"] += output["root_iterations"]
            endpoints.append({"exact_decimal_center": str(endpoint), **output})
        lower = Decimal(endpoints[0]["boundary_interval"][0])
        upper = Decimal(endpoints[-1]["boundary_interval"][1])
        # B is increasing, so the endpoint union encloses B of the exact center.
        image = arithmetic.interval(lower, upper)
        residual = image - point(request["candidate"][i])
        maximum_residual = max(maximum_residual, residual.low.copy_abs(), residual.high.copy_abs())
        result["map_intervals"].append(image.strings())
        result["residual_intervals"].append(residual.strings())
    bound = arithmetic.up.divide(maximum_residual, gap.low)
    tolerance = Decimal.from_float(request["absolute_tolerance"])
    if not bound.is_finite():
        raise engine.PrecisionUnavailable("The network error bound is nonfinite")
    result.update({"residual_norm_upper": str(maximum_residual),
                   "fixed_point_error_upper": str(bound),
                   "requested_error_exact": str(tolerance),
                   "accepted": bool(bound <= tolerance),
                   "reason": "Bound is within tolerance" if bound <= tolerance
                   else "The residual bound exceeds the requested tolerance"})
    return result


def validate(physics, inputs, weights, bias, candidate, *, absolute_tolerance=1e-10,
             precisions=(64, 128, 256), max_iterations=256):
    """Validate a candidate with a complete outward residual error bound.

    ``accepted`` means the exact-decimal error bound is no larger than the
    exact binary64 tolerance. ``not_proved`` is inconclusive: the candidate may
    be accurate and the network may still have a solution. Physical-domain and
    shape errors raise DomainError. No inputs are mutated.
    """
    started = time.perf_counter()
    request = _request(physics, inputs, weights, bias, candidate,
                       absolute_tolerance, precisions, max_iterations)
    engine = scalar_engine()
    attempts, best = [], None
    counts = {"scalar_enclosure_calls": 0, "scalar_enclosure_calls_not_completed": 0,
              "completed_scalar_root_iterations": 0, "weight_optimization_steps": 0,
              "fixed_point_iteration_steps": 0}
    for precision in request["precisions"]:
        try:
            result = _attempt(request, precision, counts)
        except (engine.PrecisionUnavailable, DecimalException, OverflowError) as error:
            result = {"precision_digits": precision, "accepted": False,
                      "reason": type(error).__name__ + ": " + str(error)}
        attempts.append(result)
        if "fixed_point_error_upper" in result and (best is None or
                Decimal(result["fixed_point_error_upper"]) < Decimal(best["fixed_point_error_upper"])):
            best = result
        if result["accepted"]:
            break
        interval = result.get("contraction_interval")
        if interval is not None and Decimal(interval[0]) >= 1:
            # Extra precision cannot make this sufficient contraction test hold.
            break
    accepted = bool(best is not None and best["accepted"])
    return {"schema": "hcsn.stationary-qvi.network-enclosure.v1",
            "status": "accepted" if accepted else "not_proved", "accepted": accepted,
            "request": request, "best_enclosure": best, "attempts": attempts,
            "contraction_proved": any(item.get("contraction_proved", False) for item in attempts),
            "counts": counts, "wall_seconds": time.perf_counter() - started,
            "scalar_source_sha256": SCALAR_SHA256,
            "input_semantics": "Exact values after finite binary64 conversion; Decimal center endpoints are never recast to float",
            "arithmetic_basis": "Pinned Decimal outward basic operations and neighboring correctly-rounded sqrt/exp",
            "scope": "Stationary coupled-boundary residual enclosure; no edit optimality, task quality or dynamic trajectory claim"}
