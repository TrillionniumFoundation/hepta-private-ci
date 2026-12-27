"""Contractive coupled layers of actual stationary reset-QVI boundaries.

This is a frozen local-control equilibrium layer, not the globally optimal
boundary of a nonstationary coupled control problem. The physical parameters
are known; reward centers are driven by u + bias + W @ b.
"""

import hashlib
import importlib.util
from pathlib import Path
import sys

import numpy as np


class DomainError(ValueError):
    """The requested solve is outside the declared numerical domain."""


_REFERENCE = None
REFERENCE_HASHES = {
    "two_regime.py": "2ec03b120dd68adecea24982c7c10ac9d4f37f5b3d9910ddb829495c2739d8a6",
    "stationary_reset_qvi.py": "34e394e63b1c1d91d8aa43d244ffa23d115abdc337e96dd99cc408f12798fead",
}


def reference():
    """Load unchanged reference modules without replacing a caller's module."""
    global _REFERENCE
    if _REFERENCE is None:
        root = (Path(__file__).resolve().parents[1] / "hcsn_audit_20261219"
                / "stationary_reset_qvi" / "two_regime_v1")
        for name, expected in REFERENCE_HASHES.items():
            if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
                raise DomainError("Frozen QVI reference changed: " + name)

        def load(name, filename):
            spec = importlib.util.spec_from_file_location(name, root / filename)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        positive = load("_hcsn_boundary_positive_reference", "stationary_reset_qvi.py")
        previous = sys.modules.get("stationary_reset_qvi")
        try:
            sys.modules["stationary_reset_qvi"] = positive
            _REFERENCE = load("_hcsn_boundary_two_regime_reference", "two_regime.py")
        finally:
            if previous is None:
                sys.modules.pop("stationary_reset_qvi", None)
            else:
                sys.modules["stationary_reset_qvi"] = previous
    return _REFERENCE


def _array(value, shape, label):
    result = np.asarray(value, dtype=float)
    if result.shape != shape or not np.isfinite(result).all():
        raise DomainError(label + " has invalid shape or nonfinite entries")
    return result


def _physics(physics):
    qvi = reference()
    try:
        p = {name: float(physics[name]) for name in qvi.PARAMETERS if name != "reward_center"}
        p["reward_center"] = 0.
        geometry = qvi._geometry(p)
        if geometry["epsilon"] < qvi.MINIMUM_RENEWAL_DENOMINATOR:
            raise DomainError("Both-regime layer requires a uniform renewal denominator")
        return p, geometry
    except (KeyError, ValueError, OverflowError, ZeroDivisionError) as error:
        raise DomainError("Invalid fixed QVI physics: " + str(error)) from error


def boundary_map(physics, center):
    p, _ = _physics(physics)
    p["reward_center"] = float(center)
    result = reference().boundary(p)
    return {"boundary": result["boundary"],
            "center_derivative": float(result["boundary_jacobian"][5]),
            "regime": result["branch"], "qvi": result}


def inverse_boundary(physics, boundary):
    """Return the unique reward center producing a specified finite boundary."""
    p, g = _physics(physics)
    b = float(boundary)
    if not np.isfinite(b):
        raise DomainError("Boundary must be finite")
    lam, q, epsilon = g["lambda"], g["q"], g["epsilon"]
    with np.errstate(over="ignore", invalid="ignore"):
        y = max(lam * (p["reset_level"] - b), 0.)
        F = reference().positive_reference._surplus_kernel(np.array([y]))[0]
        c = (b + p["drift"] / p["discount"] + 1 / lam
             + p["discount"] * p["event_cost"] / (p["reward_slope"] * epsilon)
             - q * F / (lam * epsilon))
        derivative = (epsilon - q * np.expm1(-y)) / epsilon
    if not np.isfinite([y, c, derivative]).all():
        raise DomainError("Inverse boundary exceeds the finite numerical domain")
    try:
        restored = reference().boundary({**p, "reward_center": float(c)})
    except (ValueError, OverflowError, ZeroDivisionError) as error:
        raise DomainError("Inverse leaves the admitted forward domain: " + str(error)) from error
    roundtrip_error = abs(restored["boundary"] - b)
    roundtrip_tolerance = 5e-12 * max(1., abs(b), abs(p["reset_level"]))
    if not np.isfinite(roundtrip_error) or roundtrip_error > roundtrip_tolerance:
        raise DomainError("Inverse failed its numerical forward roundtrip check")
    return {"center": float(c), "boundary_derivative": float(derivative),
            "roundtrip_error": float(roundtrip_error)}


def _network(physics, inputs, weights, bias):
    n = len(physics)
    if n < 1:
        raise DomainError("At least one cell is required")
    u = _array(inputs, (n,), "inputs")
    W = _array(weights, (n, n), "weights")
    beta = np.zeros(n) if bias is None else _array(bias, (n,), "bias")
    kappa = float(np.linalg.norm(W, ord=np.inf))
    if not kappa < 1:
        raise DomainError("This solver requires absolute row-sum contraction below one")
    for p in physics:
        _physics(p)
    return u, W, beta, kappa


def solve(physics, inputs, weights, bias=None, *, tolerance=1e-11,
          max_iterations=300, initial=None):
    """Solve b = B(u + bias + W b), retaining computed residual diagnostics.

    The stopping estimate includes the reference root/bracket diagnostics.
    It is not an all-domain floating-point roundoff bound.
    """
    u, W, beta, kappa = _network(physics, inputs, weights, bias)
    if not np.isfinite(tolerance) or tolerance <= 0:
        raise DomainError("Tolerance must be finite and positive")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise DomainError("A positive integer iteration budget is required")
    n = len(physics)
    b = np.zeros(n) if initial is None else _array(initial, (n,), "initial boundary").copy()

    def apply(value):
        centers = u + beta + W @ value
        outputs = [boundary_map(p, c) for p, c in zip(physics, centers)]
        return np.array([item["boundary"] for item in outputs]), centers, outputs

    for iteration in range(1, max_iterations + 1):
        following, _, _ = apply(b)
        step = float(np.max(np.abs(following - b)))
        b = following
        if step <= tolerance * (1 - kappa):
            expected, centers, outputs = apply(b)
            residual = float(np.max(np.abs(expected - b)))
            scalar_error = max(
                max(item["qvi"]["scaled_root_residual"],
                    float(np.ptp(item["qvi"]["bracket_final"]))) / item["qvi"]["lambda"]
                for item in outputs)
            estimate = (residual + scalar_error) / (1 - kappa)
            if estimate <= tolerance:
                D = np.array([item["center_derivative"] for item in outputs])
                return {"boundary": b, "centers": centers, "center_derivatives": D,
                        "weights": W.copy(), "bias": beta.copy(), "inputs": u.copy(),
                        "regimes": [item["regime"] for item in outputs],
                        "iterations": iteration, "contraction": kappa,
                        "fixed_point_residual": residual,
                        "scalar_root_error_estimate": scalar_error,
                        "computed_error_estimate": estimate,
                        "estimate_scope": "Computed residual and root diagnostics; full roundoff is not bounded",
                        "scope": "Frozen coupled QVI boundary layer"}
    raise DomainError("Fixed-point solve did not attain the declared stopping estimate")


def tangent(trace, input_direction, weight_direction=None, bias_direction=None):
    """Implicit derivative of the exact fixed point, evaluated at the solve."""
    b, W, D = (trace[key] for key in ("boundary", "weights", "center_derivatives"))
    n = len(b)
    du = _array(input_direction, (n,), "input direction")
    dW = np.zeros_like(W) if weight_direction is None else _array(weight_direction, W.shape, "weight direction")
    dbeta = np.zeros(n) if bias_direction is None else _array(bias_direction, (n,), "bias direction")
    return np.linalg.solve(np.eye(n) - D[:, None] * W, D * (du + dbeta + dW @ b))


def reverse(trace, boundary_cotangent):
    """Implicit VJP for inputs, local biases and cross-boundary connections."""
    b, W, D = (trace[key] for key in ("boundary", "weights", "center_derivatives"))
    n = len(b)
    bar = _array(boundary_cotangent, (n,), "boundary cotangent")
    multiplier = np.linalg.solve((np.eye(n) - D[:, None] * W).T, bar)
    drive_bar = D * multiplier
    return {"inputs": drive_bar, "bias": drive_bar.copy(), "weights": np.outer(drive_bar, b)}


def identify_connections(physics, inputs, observed_boundaries, *, condition_limit=1e8,
                         residual_tolerance=1e-9):
    """Direct affine fit from boundary observations; no probability states or BP.

    This identifies only the stationary boundary layer, with known physical
    parameters and external drives. The recovered coupling must be contractive.
    """
    n = len(physics)
    u = np.asarray(inputs, dtype=float)
    b = np.asarray(observed_boundaries, dtype=float)
    if u.ndim != 2 or u.shape[1] != n or b.shape != u.shape or not np.isfinite([u, b]).all():
        raise DomainError("Inputs and boundaries must be equal finite sample-by-cell arrays")
    if (not np.isfinite([condition_limit, residual_tolerance]).all()
            or condition_limit <= 1 or residual_tolerance <= 0):
        raise DomainError("Invalid identification limits")
    design = np.column_stack((np.ones(len(b)), b))
    singular = np.linalg.svd(design, compute_uv=False)
    if len(singular) < n + 1 or singular[-1] <= singular[0] / condition_limit:
        raise DomainError("Boundary observations do not identify affine connections")
    center = np.array([[inverse_boundary(p, value)["center"] for p, value in zip(physics, row)] for row in b])
    target = center - u
    coefficients = np.linalg.lstsq(design, target, rcond=None)[0]
    residual = float(np.max(np.abs(design @ coefficients - target)))
    if not np.isfinite(residual) or residual > residual_tolerance:
        raise DomainError("Observed boundaries do not fit the declared affine layer")
    beta, W = coefficients[0], coefficients[1:].T
    _network(physics, np.zeros(n), W, beta)
    return {"weights": W, "bias": beta, "condition": float(singular[0] / singular[-1]),
            "max_residual": residual, "optimizer_steps": 0,
            "observations": ["external_drive", "boundary"],
            "scope": "Connections of a stationary coupled QVI boundary layer only"}
