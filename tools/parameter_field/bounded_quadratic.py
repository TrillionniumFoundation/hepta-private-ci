"""Rebased, mergeable local boundary models with explicit error allowances.

These are NumPy research diagnostics. The mathematical bounds require valid
Jacobian Lipschitz/error allowances on the occupied region. This module does
not establish those assumptions, interval-enclose BLAS, or authorize adoption.
"""

from dataclasses import dataclass
import math
import numpy as np


@dataclass(frozen=True)
class BoundarySummary:
    hessian: np.ndarray
    rhs: np.ndarray
    offset: float
    hessian_error: float
    rhs_error: float
    offset_error: float
    nonlinear_coefficients: tuple
    contract: str
    owners: tuple
    observations: tuple
    payload_bytes: int


def _real(value, ndim, name):
    a = np.asarray(value)
    if (a.ndim != ndim or min(a.shape, default=0) < 1
            or not np.issubdtype(a.dtype, np.number) or np.iscomplexobj(a)):
        raise ValueError(name + " must be a nonempty real numeric array")
    a = np.array(a, dtype=np.float64, copy=True)
    if not np.isfinite(a).all():
        raise ValueError(name + " must be finite")
    return a


def _scalar(value, name, positive=False):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be a real scalar")
    x = float(value)
    if not math.isfinite(x) or x < 0 or (positive and x == 0):
        raise ValueError(name + " must be finite and " + ("positive" if positive else "nonnegative"))
    return x


def _labels(values, name):
    values = tuple(values)
    if (not values or any(not isinstance(x, str) or not x for x in values)
            or len(set(values)) != len(values)):
        raise ValueError(name + " must contain distinct nonempty strings")
    return values


def _freeze(a):
    a = np.array(a, dtype=np.float64, copy=True)
    a.flags.writeable = False
    return a


def _quantize(a, bits):
    if bits == 0:
        return a, 0., a.nbytes
    if type(bits) is not int or bits not in (8, 16, 32):
        raise ValueError("quantization bits must be 0, 8, 16 or 32")
    maximum = float(np.max(np.abs(a)))
    if maximum == 0:
        return a, 0., a.size * bits // 8 + 8
    qmax = 2**(bits - 1) - 1
    scale = math.ldexp(1., math.ceil(math.log2(maximum) - math.log2(qmax)))
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("quantization scale is unrepresentable")
    encoded = np.rint(a / scale)
    if float(np.max(np.abs(encoded))) > qmax:
        raise ValueError("quantization range exceeded")
    decoded = encoded * scale
    error = float(np.nextafter(.5 * scale * math.sqrt(a.size), math.inf))
    return decoded, error, a.size * bits // 8 + 8


def summarize(jacobian, residual_at_source, displacement, *, lipschitz,
              contract, owner, observation_ids, mass=1., quantization_bits=0):
    """Build one source model rebased to a common current parameter point.

residual_at_source is y-F(source), displacement is current-source, and
jacobian is DF(source) in the shared edit coordinates. lipschitz bounds the
operator-norm Jacobian variation of this entire residual block. mass is its
predeclared positive objective weight, not an inferred sample-count weight.
The Lipschitz region must cover source-to-current and current-to-candidate
segments; checking only the former cannot support the true-loss decrease bound.
contract identifies the current point, basis, observations and objective.
"""
    j = _real(jacobian, 2, "jacobian")
    r = _real(residual_at_source, 1, "residual")
    delta = _real(displacement, 1, "displacement")
    ids = _labels(observation_ids, "observation_ids")
    if j.shape != (len(r), len(delta)) or len(ids) != len(r):
        raise ValueError("residual, Jacobian, displacement or observation shape mismatch")
    if not isinstance(contract, str) or not contract or not isinstance(owner, str) or not owner:
        raise ValueError("contract and owner must be nonempty strings")
    lip, weight = _scalar(lipschitz, "lipschitz"), _scalar(mass, "mass", True)
    if type(quantization_bits) is not int:
        raise ValueError("quantization_bits must be an integer")
    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
        rebased = r - j @ delta
        tau, jnorm, rnorm = map(float, (np.linalg.norm(delta), np.linalg.norm(j, 2),
                                      np.linalg.norm(rebased)))
        ej, er = lip * tau, .5 * lip * tau * tau
        h, ehq, bh = _quantize(weight * (j.T @ j), quantization_bits)
        b, ebq, bb = _quantize(weight * (j.T @ rebased), quantization_bits)
        eh = weight * (2 * jnorm * ej + ej * ej) + ehq
        eb = weight * (jnorm * er + ej * rnorm + ej * er) + ebq
        ec = weight * (rnorm * er + .5 * er * er)
        coefficients = (weight * .5 * (rnorm + er) * lip,
                        weight * .5 * (jnorm + ej) * lip, weight * .125 * lip * lip)
        offset = weight * .5 * float(rebased @ rebased)
    numbers = [offset, eh, eb, ec, *coefficients]
    if not all(math.isfinite(x) and x >= 0 for x in numbers):
        raise ValueError("summary exceeds the finite numerical profile")
    return BoundarySummary(_freeze(h), _freeze(b), offset, eh, eb, ec,
                           coefficients, contract, (owner,), tuple(sorted(ids)),
                           bh + bb + 8 * 7)


def _validate(s):
    if not isinstance(s, BoundarySummary):
        raise ValueError("expected a BoundarySummary")
    h, b = _real(s.hessian, 2, "hessian"), _real(s.rhs, 1, "rhs")
    if h.shape != (len(b), len(b)) or not np.array_equal(h, h.T):
        raise ValueError("summary Hessian must be exactly symmetric and match rhs")
    _labels(s.owners, "owners")
    _labels(s.observations, "observations")
    if not isinstance(s.contract, str) or not s.contract:
        raise ValueError("missing contract")
    if len(s.nonlinear_coefficients) != 3:
        raise ValueError("three nonlinear remainder coefficients required")
    for x in (s.offset, s.hessian_error, s.rhs_error, s.offset_error,
              *s.nonlinear_coefficients):
        _scalar(x, "summary allowance")
    if type(s.payload_bytes) is not int or s.payload_bytes < 0:
        raise ValueError("invalid payload count")
    return h, b


def merge(summaries, *, expected_owners):
    """Sum disjoint blocks once, after checking the complete expected owner set.

Identifiers are caller-supplied accounting labels, not evidence of authenticity.
Payload counts are modeled leaf numeric bytes, excluding identifiers, topology,
framing, source-data distribution and final candidate broadcast.
"""
    items = tuple(summaries)
    if not items:
        raise ValueError("at least one summary required")
    expected = set(_labels(expected_owners, "expected owners"))
    first_h, first_b = _validate(items[0])
    h, b = np.zeros_like(first_h), np.zeros_like(first_b)
    owners, observations = [], []
    for s in sorted(items, key=lambda value: value.owners):
        sh, sb = _validate(s)
        if s.contract != items[0].contract or sh.shape != h.shape:
            raise ValueError("incompatible current-point, coordinate or objective contract")
        owners.extend(s.owners)
        observations.extend(s.observations)
        h += sh
        b += sb
    _labels(owners, "owners")
    _labels(observations, "observations")
    if set(owners) != expected:
        raise ValueError("owner coverage is incomplete or unexpected")
    if not np.isfinite(h).all() or not np.isfinite(b).all():
        raise ValueError("nonfinite aggregate")
    total = lambda name: math.fsum(getattr(s, name) for s in items)
    out = BoundarySummary(_freeze(h), _freeze(b), total("offset"),
        total("hessian_error"), total("rhs_error"), total("offset_error"),
        tuple(math.fsum(s.nonlinear_coefficients[k] for s in items) for k in range(3)),
        items[0].contract, tuple(sorted(owners)), tuple(sorted(observations)),
        sum(s.payload_bytes for s in items))
    _validate(out)
    return out


def assess_step(summary, step, *, ridge):
    """Bound quadratic-solve error and local regularized true-loss decrease.

ridge>0 supplies the lower eigenvalue bound of the exact current Gauss-Newton
matrix. The nonlinear penalty concerns this supplied finite residual objective.
It is not a population generalization or global NDU improvement assertion.
"""
    h, b = _validate(summary)
    v = _real(step, 1, "step")
    lam = _scalar(ridge, "ridge", True)
    if v.shape != b.shape:
        raise ValueError("step dimension mismatch")
    system = h + lam * np.eye(len(v))
    norm = float(np.linalg.norm(v))
    residual = float(np.linalg.norm(system @ v - b))
    error = residual + summary.hessian_error * norm + summary.rhs_error
    predicted = float(b @ v - .5 * (v @ system @ v))
    uncertainty = summary.rhs_error * norm + .5 * summary.hessian_error * norm * norm
    nonlinear = math.fsum(c * norm**p for c, p in zip(summary.nonlinear_coefficients, (2, 3, 4)))
    result = {"step_norm": norm, "linear_residual": residual,
        "parameter_error_bound": error / lam,
        "quadratic_suboptimality_bound": error * error / (2 * lam),
        "predicted_decrease": predicted, "quadratic_uncertainty": uncertainty,
        "nonlinear_remainder": nonlinear,
        "descent_lower_bound": predicted - uncertainty - nonlinear,
        "assumptions_verified": False, "interval_rounding_verified": False}
    if not all(math.isfinite(x) for x in result.values()):
        raise ValueError("step assessment is nonfinite")
    result["positive_model_margin"] = result["descent_lower_bound"] > 0
    return result


def solve_step(summary, *, ridge, radius):
    """Solve the approximate SPD system and radially limit the proposed step.

Radial limiting is a feasible proposal; it is not the exact constrained
quadratic minimizer. assess_step remains valid for that proposal.
"""
    h, b = _validate(summary)
    lam, radius = _scalar(ridge, "ridge", True), _scalar(radius, "radius", True)
    system = h + lam * np.eye(len(b))
    np.linalg.cholesky(system)
    step = np.linalg.solve(system, b)
    norm = float(np.linalg.norm(step))
    if norm > radius:
        step *= radius / norm
    return _freeze(step), assess_step(summary, step, ridge=lam)
