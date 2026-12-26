"""Outward residual certification of stationary QVI network eta derivatives.

The boundary candidate, W, and physical parameters denote exact binary64
values. Complete point-residual, derivative-endpoint and linear-residual bounds
certify G=(I-DW)^-1 D, eta JVP and eta VJP under the pinned Decimal contract.
No dynamic-network, physical-parameter-gradient or training claim is made.
"""

from decimal import Decimal, DecimalException
import hashlib
import importlib.util
import math
from pathlib import Path
import time

import numpy as np


PINS = {
    "qvi_numerics_v2/enclosed_network.py": "c351101e1066c90cdbb2d2b9e08dd31bc65109a9d188f064e33495fb6b0f0ca4",
    "qvi_numerics_v3/boundary_and_slope.py": "c8b47b141ec8691a287cc2c9c518f1f86d31580bcfea128c979860a804311de3",
    "qvi_numerics_v2/enclosed_boundary.py": "7328d93f7c8f4bb74f11666b9f389e527f3e82c21d77337971f1c600ef8f2145",
}
MAX_CELLS = 16
_MODULES = None


class DomainError(ValueError):
    pass


def modules():
    global _MODULES
    if _MODULES is None:
        root = Path(__file__).resolve().parent.parent
        for relative, digest in PINS.items():
            if hashlib.sha256((root / relative).read_bytes()).hexdigest() != digest:
                raise DomainError("Frozen dependency changed: " + relative)
        loaded = []
        for relative in tuple(PINS)[:2]:
            path = root / relative
            spec = importlib.util.spec_from_file_location("_stationary_bp_" + path.stem, path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            loaded.append(module)
        _MODULES = tuple(loaded)
    return _MODULES


def maxabs(interval):
    return max(interval.low.copy_abs(), interval.high.copy_abs())


def norm_upper(arithmetic, values, norm):
    if norm == "infinity":
        return max((Decimal.from_float(float(x)).copy_abs() for x in values), default=Decimal(0))
    total = Decimal(0)
    for value in values:
        total = arithmetic.up.add(total, Decimal.from_float(float(value)).copy_abs())
    return total


def row_norm_upper(arithmetic, matrix):
    return max((norm_upper(arithmetic, row, "one") for row in matrix), default=Decimal(0))


def product_enclosure(arithmetic, matrix, vector, candidate, matrix_error, transpose):
    """Include the returned vector's final binary64 multiplication/rounding error."""
    point = arithmetic.point
    n = len(vector)
    residuals = []
    for i in range(n):
        exact = point(0)
        for j in range(n):
            exact = exact + point(matrix[j][i] if transpose else matrix[i][j]) * point(vector[j])
        residuals.append(point(candidate[i]) - exact)
    if transpose:
        residual_norm = Decimal(0)
        for value in residuals:
            residual_norm = arithmetic.up.add(residual_norm, maxabs(value))
    else:
        residual_norm = max(maxabs(value) for value in residuals)
    vector_norm = norm_upper(arithmetic, vector, "one" if transpose else "infinity")
    error = (point(residual_norm) + point(matrix_error) * point(vector_norm)).high
    return {"candidate": list(map(float, candidate)), "residual_intervals": [r.strings() for r in residuals],
            "residual_norm_upper": str(residual_norm), "input_norm_upper": str(vector_norm),
            "error_upper": str(error), "norm": "one" if transpose else "infinity"}


def _attempt(request, fixed, precision, counts, result):
    _, slopes = modules()
    arithmetic = slopes.engine.Arithmetic(precision)
    point = arithmetic.point
    n, W = len(request["physics"]), request["weights"]
    kappa = row_norm_upper(arithmetic, W)
    gap = (point(1) - point(kappa)).low
    result.update({"precision_digits": precision, "accepted": False, "kappa_upper": str(kappa),
              "contraction_gap_lower": str(gap), "center_intervals": [],
              "derivative_endpoint_results": [], "derivative_intervals": []})
    if gap <= 0:
        result["reason"] = "Strict contraction was not proved at this precision"
        return result
    boundary_error = Decimal(fixed["best_enclosure"]["fixed_point_error_upper"])
    radius = (point(kappa) * point(boundary_error)).high
    uncertainty = arithmetic.interval(radius.copy_negate(), radius)
    diagonal, derivative_errors = [], []
    for i, physical in enumerate(request["physics"]):
        center = point(request["inputs"][i]) + point(request["bias"][i])
        for w, b in zip(W[i], request["candidate"]):
            center = center + point(w) * point(b)
        center = center + uncertainty
        result["center_intervals"].append(center.strings())
        endpoints = []
        result["derivative_endpoint_results"].append(endpoints)
        for endpoint in ([center.low] if center.low == center.high else [center.low, center.high]):
            counts["slope_endpoint_calls_attempted"] += 1
            try:
                # Exact outward Decimal endpoints never pass through float().
                enclosed = slopes.enclose_at_precision(physical, endpoint,
                    request["endpoint_boundary_absolute_tolerance"], 0.,
                    request["endpoint_derivative_absolute_tolerance"],
                    request["endpoint_derivative_relative_tolerance"], precision,
                    request["max_iterations"])
            except (slopes.PrecisionUnavailable, DecimalException, OverflowError) as error:
                counts["slope_endpoint_calls_not_completed"] += 1
                result["reason"] = "Slope endpoint unavailable: " + str(error)
                result["failed_endpoint"] = {"cell": i, "exact_decimal_center": str(endpoint)}
                return result
            counts["slope_endpoint_calls_completed"] += 1
            counts["completed_slope_root_iterations"] += enclosed["root_iterations"]
            endpoints.append({"exact_decimal_center": str(endpoint), **enclosed})
        derivative = arithmetic.interval(Decimal(endpoints[0]["center_derivative_interval"][0]),
                                         Decimal(endpoints[-1]["center_derivative_interval"][1]))
        midpoint = arithmetic.near.divide(arithmetic.near.add(derivative.low, derivative.high), Decimal(2))
        value = float(midpoint)
        if not math.isfinite(value):
            raise slopes.PrecisionUnavailable("No finite derivative representative")
        diagonal.append(value)
        derivative_errors.append(maxabs(derivative - point(value)))
        result["derivative_intervals"].append(derivative.strings())
    eD = max(derivative_errors)
    result.update({"diagonal_candidate": diagonal, "diagonal_error_upper": str(eD),
                   "diagonal_component_errors_upper": [str(x) for x in derivative_errors],
                   "fixed_point_error_upper": str(boundary_error),
                   "center_uncertainty_radius_upper": str(radius)})
    if request["jacobian_candidate"] is None:
        counts["linear_solves_attempted"] += 1
        try:
            values = np.asarray(diagonal)
            G = np.linalg.solve(np.eye(n) - values[:, None] * np.asarray(W), np.diag(values))
        except np.linalg.LinAlgError as error:
            result["reason"] = "Candidate linear solve unavailable: " + str(error)
            return result
        counts["linear_solves_completed"] += 1
    else:
        G = np.asarray(request["jacobian_candidate"], dtype=float)
    if not np.isfinite(G).all():
        result["reason"] = "Candidate Jacobian is nonfinite"
        return result
    result["jacobian_candidate"] = G.tolist()
    gnorm = row_norm_upper(arithmetic, G)
    residuals, row_bounds = [], []
    for i in range(n):
        row, norm = [], Decimal(0)
        for j in range(n):
            inner = point(int(i == j))
            for k in range(n):
                inner = inner + point(W[i][k]) * point(float(G[k, j]))
            residual = point(float(G[i, j])) - point(diagonal[i]) * inner
            row.append(residual.strings())
            norm = arithmetic.up.add(norm, maxabs(residual))
        residuals.append(row)
        row_bounds.append(norm)
    residual_norm = max(row_bounds)
    numerator = (point(residual_norm) + point(eD) * (point(1) + point(kappa) * point(gnorm))).high
    gerror = arithmetic.up.divide(numerator, gap)
    if not gerror.is_finite():
        raise slopes.PrecisionUnavailable("Nonfinite Jacobian error bound")
    result.update({"linear_residual_intervals": residuals, "linear_residual_row_norms_upper": list(map(str, row_bounds)),
                   "linear_residual_norm_upper": str(residual_norm), "candidate_jacobian_norm_upper": str(gnorm),
                   "jacobian_error_upper": str(gerror), "jacobian_error_norm": "induced_infinity",
                   "jacobian_requested_tolerance_exact": str(Decimal.from_float(request["jacobian_tolerance"]))})
    accepted = gerror <= Decimal.from_float(request["jacobian_tolerance"])
    score = arithmetic.up.divide(gerror, Decimal.from_float(request["jacobian_tolerance"]))
    for name, transpose in (("jvp", False), ("vjp", True)):
        vector = request[name + "_vector"]
        if vector is None:
            continue
        counts["binary64_matrix_vector_products"] += 1
        candidate = (G.T if transpose else G) @ np.asarray(vector)
        if not np.isfinite(candidate).all():
            result["reason"] = "Nonfinite " + name + " candidate"
            return result
        product = product_enclosure(arithmetic, G, vector, candidate, gerror, transpose)
        error, tolerance = Decimal(product["error_upper"]), Decimal.from_float(request[name + "_tolerance"])
        product["requested_tolerance_exact"] = str(tolerance)
        product["accepted"] = error <= tolerance
        result[name] = product
        accepted = accepted and product["accepted"]
        score = max(score, arithmetic.up.divide(error, tolerance))
    result.update({"accepted": bool(accepted), "maximum_budget_ratio_upper": str(score),
                   "reason": "All requested outward derivative bounds passed" if accepted
                   else "At least one requested derivative bound was not proved"})
    return result


def certify(physics, inputs, weights, bias, candidate, *, jacobian_candidate=None,
            jvp_vector=None, vjp_vector=None, boundary_tolerance=1e-10,
            jacobian_tolerance=1e-7, jvp_tolerance=1e-7, vjp_tolerance=1e-7,
            endpoint_boundary_absolute_tolerance=1e-12,
            endpoint_derivative_absolute_tolerance=1e-30,
            endpoint_derivative_relative_tolerance=1e-12,
            precisions=(64, 128, 256), max_iterations=256):
    """Certify the ideal stationary eta Jacobian and optional fixed-vector products.

JVP uses infinity norm; VJP uses one norm. Product roundoff is separately
enclosed. An unaccepted result is inconclusive, never a no-solution claim.
"""
    started = time.perf_counter()
    network, slopes = modules()
    request = network._request(physics, inputs, weights, bias, candidate,
                               boundary_tolerance, precisions, max_iterations)
    n = len(request["physics"])
    if n > MAX_CELLS:
        raise DomainError("This cubic residual validator supports at most sixteen cells")
    for name, value, zero_allowed in (
        ("jacobian_tolerance", jacobian_tolerance, False), ("jvp_tolerance", jvp_tolerance, False),
        ("vjp_tolerance", vjp_tolerance, False),
        ("endpoint_boundary_absolute_tolerance", endpoint_boundary_absolute_tolerance, False),
        ("endpoint_derivative_absolute_tolerance", endpoint_derivative_absolute_tolerance, False),
        ("endpoint_derivative_relative_tolerance", endpoint_derivative_relative_tolerance, True)):
        value = network._number(value, name)
        if value < 0 or (value == 0 and not zero_allowed):
            raise DomainError("Invalid positive error budget: " + name)
        request[name] = value
    for name, value in (("jvp_vector", jvp_vector), ("vjp_vector", vjp_vector)):
        request[name] = None if value is None else network._vector(value, n, name)
    if jacobian_candidate is not None:
        if len(jacobian_candidate) != n:
            raise DomainError("Invalid Jacobian candidate shape")
        jacobian_candidate = [network._vector(row, n, "Jacobian row") for row in jacobian_candidate]
    request["jacobian_candidate"] = jacobian_candidate
    counts = {"slope_endpoint_calls_attempted": 0, "slope_endpoint_calls_completed": 0,
              "slope_endpoint_calls_not_completed": 0, "completed_slope_root_iterations": 0,
              "linear_solves_attempted": 0, "linear_solves_completed": 0,
              "binary64_matrix_vector_products": 0, "parameter_training_steps": 0}
    fixed = network.validate(physics, inputs, weights, bias, candidate,
                             absolute_tolerance=boundary_tolerance,
                             precisions=precisions, max_iterations=max_iterations)
    attempts, best = [], None
    if fixed["accepted"]:
        for precision in request["precisions"]:
            if precision < fixed["best_enclosure"]["precision_digits"]:
                continue
            result = {"precision_digits": precision, "accepted": False}
            try:
                result = _attempt(request, fixed, precision, counts, result)
            except (slopes.PrecisionUnavailable, DecimalException, OverflowError) as error:
                result.update({"accepted": False, "reason": type(error).__name__ + ": " + str(error)})
            attempts.append(result)
            if "maximum_budget_ratio_upper" in result and (best is None or
                    Decimal(result["maximum_budget_ratio_upper"]) < Decimal(best["maximum_budget_ratio_upper"])):
                best = result
            if result["accepted"]:
                break
    accepted = bool(best is not None and best["accepted"])
    return {"schema": "hcsn.stationary-qvi.network-bp-enclosure.v1", "accepted": accepted,
            "status": "accepted" if accepted else "not_proved", "request": request,
            "boundary_validation": fixed, "best_enclosure": best, "attempts": attempts,
            "counts": counts, "wall_seconds": time.perf_counter()-started,
            "source_sha256": PINS, "input_semantics": "Exact finite binary64 inputs; derivative endpoints remain exact Decimal",
            "count_scope": "Endpoint attempts and successful returned iterations are separate; failed internals expose no iteration count. Boundary validation counters and all attempts are retained separately.",
            "arithmetic_basis": "Pinned outward Decimal contract, not a machine formal proof",
            "scope": "Stationary eta Jacobian/JVP/VJP only; fixed direction vectors, no loss-gradient, dynamic or physical-parameter error guarantee",
            "all_solutions_or_accurate_derivatives_excluded": False}
