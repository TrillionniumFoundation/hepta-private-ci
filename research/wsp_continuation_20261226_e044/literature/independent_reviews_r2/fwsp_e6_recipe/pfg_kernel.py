"""Independent implementation of FWSP v4 rank-one hard Protected FisherGate.

Source: arXiv:2611.34612v4, Section 3.2, Eq. (1), Table 3.
This is an arithmetic proposal kernel, not the authors' benchmark code.
No checkpoint I/O, model forward, data sampling, autograd, or deployment.
Returned numerical diagnostics are not interval certificates.
"""
from fractions import Fraction as F
import numpy as np


DIRECTION_FLOOR = 2.0 ** -40
BASIS_TOLERANCE = 2.0 ** -40


def protected_fisher_direction(metric, contrast, protected_basis):
    """Minimize .5*d.T*A*d - contrast.T*d subject to Q.T*d == 0.

    The nonzero minimizer's Euclidean direction is the canonical rank-one
    PFG direction. Q is supplied, not selected or truncated by this function.
    All guarantees referring to exact orthogonality are real-arithmetic
    statements; the returned leakage and KKT residual are numerical.
    """
    A = np.asarray(metric, dtype=np.float64)
    mu = np.asarray(contrast, dtype=np.float64)
    Q = np.asarray(protected_basis, dtype=np.float64)
    if A.ndim != 2 or A.shape[0] != A.shape[1] or not A.shape[0]:
        raise ValueError("metric must be a nonempty square matrix")
    d = A.shape[0]
    if mu.shape != (d,) or Q.ndim != 2 or Q.shape[0] != d or Q.shape[1] > d:
        raise ValueError("contrast or protected basis shape mismatch")
    if not all(np.isfinite(x).all() for x in (A, mu, Q)):
        raise ValueError("nonfinite input")
    scale = max(1.0, float(np.max(np.abs(A))))
    if float(np.max(np.abs(A - A.T))) > BASIS_TOLERANCE * scale:
        raise ValueError("metric not numerically symmetric")
    # This is an explicit numerical symmetrization, not an exact-A claim.
    A = A / 2.0 + A.T / 2.0
    np.linalg.cholesky(A)
    k = Q.shape[1]
    if k and not np.allclose(Q.T @ Q, np.eye(k),
                             atol=BASIS_TOLERANCE, rtol=BASIS_TOLERANCE):
        raise ValueError("protected basis is not numerically orthonormal")
    if k == d:
        return {"status": "abstain_full_protected_span", "raw": np.zeros(d),
                "unit": None, "protected_rank": k, "dimension": d}
    rhs = np.column_stack((mu, Q))
    solved = np.linalg.solve(A, rhs)
    base, AQ = solved[:, 0], solved[:, 1:]
    if k:
        nu = np.linalg.solve(Q.T @ AQ, Q.T @ base)
        raw = base - AQ @ nu
    else:
        nu, raw = np.empty(0), base
    if not np.isfinite(raw).all():
        raise FloatingPointError("nonfinite proposal")
    with np.errstate(over="ignore", invalid="ignore"):
        norm = float(np.linalg.norm(raw))
        orientation = float(mu @ raw)
        residual = A @ raw - mu + Q @ nu
        protected_response = Q.T @ raw
    if not np.isfinite(norm):
        raise FloatingPointError("nonfinite raw direction norm")
    if not np.isfinite(orientation):
        raise FloatingPointError("nonfinite direction orientation")
    if not np.isfinite(residual).all():
        raise FloatingPointError("nonfinite KKT residual")
    if not np.isfinite(protected_response).all():
        raise FloatingPointError("nonfinite protection leakage")
    leakage = float(np.max(np.abs(protected_response))) if k else 0.0
    diagnostics = {
        "raw": raw, "protected_rank": k, "dimension": d,
        "numerical_kkt_residual_inf": float(np.max(np.abs(residual))),
        "numerical_protection_leak_inf": leakage,
        "numerical_orientation": orientation,
        "raw_norm": norm,
    }
    if norm <= DIRECTION_FLOOR:
        return dict(diagnostics, status="abstain_numerically_zero_direction",
                    unit=None)
    unit = raw / norm
    if not np.isfinite(unit).all() or orientation <= 0.0:
        raise FloatingPointError("invalid direction orientation or scale")
    return dict(diagnostics, status="proposal", unit=unit)


def common_continuation_delta(unit_direction, gain):
    """Prepare three equal 49-coordinate rows; does not edit any model."""
    direction = np.asarray(unit_direction, dtype=np.float64)
    gain = float(gain)
    if direction.shape != (49,) or not np.isfinite(direction).all():
        raise ValueError("original E6 head requires 49 finite coordinates")
    if not np.isfinite(gain) or gain <= 0:
        raise ValueError("gain must be positive and finite")
    if abs(float(direction @ direction) - 1.0) > 2.0 ** -36:
        raise ValueError("expected a numerical Euclidean unit direction")
    delta = np.tile(-gain * direction, (3, 1))
    if not np.isfinite(delta).all():
        raise FloatingPointError("nonfinite requested delta")
    return delta


def requested_radius_check(delta, radius):
    """Exact check of the requested F64 words only, not saved-old delta."""
    delta = np.asarray(delta, dtype=np.float64)
    radius = F(radius)
    if delta.shape != (3, 49) or not np.isfinite(delta).all() or radius <= 0:
        raise ValueError("invalid requested-head budget input")
    norm_squared = sum((F(float(x)) ** 2 for x in delta.ravel()), F())
    return {"requested_norm_squared": norm_squared, "radius_squared": radius ** 2,
            "passed": norm_squared <= radius ** 2,
            "certifies_effective_saved_delta": False}
