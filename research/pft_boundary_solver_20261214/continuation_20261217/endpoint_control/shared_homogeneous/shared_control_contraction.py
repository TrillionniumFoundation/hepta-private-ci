"""Numerical near-identity shared matrix control prototype.

Model: F'=A F, F(0)=I, F(T)X=Y; minimum 1/2 integral ||A||_F^2.
The rational moment gate is conditional on genuine aligned source rows.
NumPy computations are binary64 approximations, not interval proofs.
No LLM quality, historical weight recovery, speedup or HIA execution claim.

Theory Git blob 4ba9b26ad14d7eb7416ec196e38e088e092d49cf.
Unchanged imported moment reference: a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
import numpy as np
from shared_moment_reachability import (
    SharedMoments, diagnose_reachability, _multiply, _pivot_columns, _columns,
)

RHO = 1.0 / 32.0
DELTA_LIMIT = Fraction(7, 320)
DELTA_LIMIT_SQUARED = DELTA_LIMIT ** 2
Q_UPPER = Fraction(585, 1984)
FLOAT_ORTHOGONALITY_FACTOR = 256.0
MAX_BASIS_CONDITION = 1.0e10
TAYLOR_DEGREE = 16


class OutsideProvedRegion(ValueError):
    """Outside this sufficient region; the endpoint may still be reachable."""


class EndpointNotReachable(ValueError):
    """The genuine-row exact reachability conditions fail."""


class NumericalRangeError(ArithmeticError):
    """Binary64 range/conditioning failure, not mathematical unreachability."""


class NumericalConvergenceError(ArithmeticError):
    """The bounded numerical iteration failed its measured residual gate."""


def _norm(a):
    if a.size == 0:
        return 0.0
    scale = float(np.max(np.abs(a)))
    if not math.isfinite(scale):
        raise NumericalRangeError("nonfinite matrix")
    if scale == 0.0:
        return 0.0
    value = scale * math.sqrt(float(np.sum((a / scale) ** 2)))
    if not math.isfinite(value):
        raise NumericalRangeError("norm overflow")
    return value


def _float_matrix(a, *, label):
    try:
        out = np.asarray([[float(x) for x in row] for row in a],
                         dtype=np.float64)
    except (OverflowError, ValueError) as exc:
        raise NumericalRangeError(label + " cannot be represented") from exc
    if not np.isfinite(out).all():
        raise NumericalRangeError(label + " contains nonfinite conversion")
    for row, converted in zip(a, out):
        for exact, approx in zip(row, converted):
            if exact != 0 and approx == 0.0:
                raise NumericalRangeError(label + " nonzero entry underflow")
    return out


def _real_array(value, *, label):
    raw = np.asarray(value)
    if np.iscomplexobj(raw) or raw.dtype.kind not in "fiu":
        raise ValueError(label + " must contain real numeric values")
    result = np.array(raw, dtype=np.float64, copy=True)
    if result.ndim != 2 or not np.isfinite(result).all():
        raise ValueError(label + " must be a finite matrix")
    return result


def _time(value):
    if isinstance(value, bool):
        raise ValueError("T must be positive and finite")
    try:
        t = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise NumericalRangeError("T conversion failed") from exc
    if not math.isfinite(t) or t <= 0:
        raise NumericalRangeError("T must be representably positive and finite")
    return t


def _energy(gamma, duration):
    scale = float(np.max(np.abs(gamma))) if gamma.size else 0.0
    if scale == 0.0:
        return 0.0
    squares = float(np.sum((gamma / scale) ** 2))
    m, e = math.frexp(scale)
    tm, te = math.frexp(duration)
    try:
        energy = math.ldexp((m * m * squares) / tm, 2 * e - te - 1)
    except OverflowError as exc:
        raise NumericalRangeError("nonzero control energy overflow") from exc
    if not math.isfinite(energy) or energy == 0.0:
        raise NumericalRangeError("nonzero control energy outside binary64 range")
    return energy


def _expm1_small(a):
    """No identity term; truncation and floating arithmetic errors differ."""
    if a.size == 0:
        return a.copy()
    if _norm(a) > 0.13:
        raise NumericalRangeError("small-exponential range exceeded")
    term, result = a.copy(), a.copy()
    for k in range(2, TAYLOR_DEGREE + 1):
        term = (term @ a) / k
        result += term
    if not np.isfinite(result).all():
        raise NumericalRangeError("matrix exponential became nonfinite")
    return result


def _phi_minus_identity(n, normalized_time=1.0):
    z = normalized_time * n
    ea = _expm1_small(z - z.T)
    eb = _expm1_small(z.T)
    return ea + eb + ea @ eb


@dataclass(frozen=True)
class ExactLocalDecision:
    status: str
    reason: str
    rank: int
    displacement_squared: Fraction | None
    projector: tuple | None
    displacement_map: tuple | None
    exact_basis: tuple | None

    def as_dict(self):
        return {
            "status": self.status, "reason": self.reason, "rank": self.rank,
            "displacement_squared": (None if self.displacement_squared is None
                                     else str(self.displacement_squared)),
            "threshold_squared": str(DELTA_LIMIT_SQUARED),
            "arithmetic": "exact Fraction",
            "genuine_aligned_same_coordinate_rows_required": True,
            "source_authentication_established": False,
            "floating_solution_validated_by_interval_arithmetic": False,
        }


def diagnose_local_moments(statistics):
    if not isinstance(statistics, SharedMoments):
        raise ValueError("SharedMoments required")
    reach = diagnose_reachability(statistics)
    if reach.status != "reachable":
        return ExactLocalDecision("not_reachable", reach.reason, reach.rank_gram,
                                  None, None, None, None)
    projector = _multiply(statistics.gram, reach.gram_pseudoinverse)
    displacement = tuple(tuple(x - y for x, y in zip(ar, br))
                         for ar, br in zip(reach.least_squares_map, projector))
    squared = sum((x * x for row in displacement for x in row), Fraction(0))
    basis = _columns(statistics.gram, _pivot_columns(statistics.gram))
    inside = squared <= DELTA_LIMIT_SQUARED
    return ExactLocalDecision(
        "admitted" if inside else "outside_proved_region",
        "rational_local_gate" if inside else "local_distance_bound_exceeded",
        reach.rank_gram, squared, projector, displacement, basis)


@dataclass
class LocalControl:
    duration: float
    basis: np.ndarray
    u_compressed: np.ndarray
    displacement_compressed: np.ndarray
    gamma_compressed: np.ndarray
    dimension: int
    rank: int
    iterations: int
    residual_history: tuple
    original_input_residual: float
    input_orthogonality_error: float
    projection_displacement_error: float
    energy: float
    exact_moment_gate: dict | None = None

    @property
    def compressed_dimension(self):
        return self.basis.shape[1]

    @property
    def gamma(self):
        return self.basis @ self.gamma_compressed

    @property
    def n_compressed(self):
        return self.gamma_compressed @ self.u_compressed.T

    @property
    def n(self):
        return self.basis @ self.n_compressed @ self.basis.T

    def _s(self, normalized_time):
        s = float(normalized_time)
        if not math.isfinite(s) or not 0.0 <= s <= 1.0:
            raise ValueError("normalized time must be in [0,1]")
        return s

    def flow(self, normalized_time):
        increment = _phi_minus_identity(self.n_compressed,
                                         self._s(normalized_time))
        return np.eye(self.dimension) + self.basis @ increment @ self.basis.T

    def flow_increment(self, normalized_time):
        return (self.basis @ _phi_minus_identity(self.n_compressed,
                                                 self._s(normalized_time))
                @ self.basis.T)

    def apply(self, state, normalized_time=1.0):
        state = _real_array(state, label="state")
        if state.shape[0] != self.dimension:
            raise ValueError("state must have dimension rows")
        increment = _phi_minus_identity(self.n_compressed,
                                         self._s(normalized_time))
        return state + self.basis @ (increment @ (self.basis.T @ state))

    def control(self, normalized_time):
        s, n = self._s(normalized_time), self.n_compressed
        rotation = np.eye(len(n)) + _expm1_small(s * (n - n.T))
        numerator = self.basis @ (rotation @ n @ rotation.T) @ self.basis.T
        with np.errstate(over="ignore", under="ignore", invalid="ignore"):
            result = numerator / self.duration
        if not np.isfinite(result).all():
            raise NumericalRangeError("control amplitude overflow")
        if np.any((numerator != 0.0) & (result == 0.0)):
            raise NumericalRangeError("control amplitude entry underflow")
        return result

    def as_dict(self):
        residual = self.residual_history[-1]
        return {
            "schema": "hepta.shared-local-control.binary64.reference.v1",
            "dimension": self.dimension, "rank": self.rank,
            "compressed_dimension": self.compressed_dimension,
            "iterations": self.iterations,
            "measured_compressed_endpoint_residual": residual,
            "measured_original_endpoint_increment_residual":
                self.original_input_residual,
            "input_orthogonality_error": self.input_orthogonality_error,
            "projection_displacement_error": self.projection_displacement_error,
            "energy_of_computed_geodesic": self.energy,
            "duration": self.duration,
            "computed_gamma_norm": _norm(self.gamma_compressed),
            "residual_history": list(self.residual_history),
            "ideal_exact_residual_parameter_bound":
                residual / (1.0 - float(Q_UPPER)),
            "exact_moment_gate": self.exact_moment_gate,
            "rounding_error_bound_established": False,
            "interval_verified_global_solution": False,
            "matrix_exponential_taylor_degree": TAYLOR_DEGREE,
            "training_backpropagation_used": False,
            "llm_quality_measured": False, "hia_native_execution": False,
        }


def solve_local_frames(u, displacement, *, duration=1.0,
                       relative_tolerance=2.0e-15, max_iterations=64):
    """Solve V=U+displacement without subtracting nearly equal matrices.

    Exact global optimality is proved for exact orthonormal U and
    ||displacement||F <= 7/320. Here only measured binary64 residuals are
    reported; no rounding guarantee is manufactured. Separate displacement
    retains increments smaller than a unit-scale ULP.
    """
    u = _real_array(u, label="U")
    displacement = _real_array(displacement, label="displacement")
    d, r = u.shape
    if d < 1 or r > d or displacement.shape != u.shape:
        raise ValueError("shapes must be d by r with 0 <= r <= d")
    t = _time(duration)
    if not 0 < relative_tolerance < 1:
        raise ValueError("relative_tolerance must be in (0,1)")
    if type(max_iterations) is not int or not 1 <= max_iterations <= 10000:
        raise ValueError("max_iterations must be a positive bounded integer")
    orthogonality_error = _norm(u.T @ u - np.eye(r))
    orthogonality_limit = (FLOAT_ORTHOGONALITY_FACTOR
                           * np.finfo(np.float64).eps * max(1, r))
    if orthogonality_error > orthogonality_limit:
        raise NumericalRangeError("input frame is not numerically orthonormal")
    delta = _norm(displacement)
    if delta > float(DELTA_LIMIT):
        raise OutsideProvedRegion("endpoint outside the proved local region")
    if r == 0:
        q = np.empty((d, 0))
        uc = dc = gamma = np.empty((0, 0))
        return LocalControl(t, q, uc, dc, gamma, d, r, 0, (0.0,),
                            0.0, orthogonality_error, 0.0, 0.0)
    # No numerical rank truncation. Extra columns in reduced QR are harmless
    # and avoid guessing which tiny displacement directions can be dropped.
    q, _ = np.linalg.qr(np.concatenate((u, displacement), axis=1),
                        mode="reduced")
    uc, dc = q.T @ u, q.T @ displacement
    projection_error = _norm(displacement - q @ dc)
    gamma, history, converged = np.zeros_like(dc), [], False
    tolerance = relative_tolerance * delta
    if delta > 0.0 and tolerance == 0.0:
        raise NumericalRangeError("requested residual tolerance underflow")
    for iteration in range(max_iterations + 1):
        n = gamma @ uc.T
        residual = dc - _phi_minus_identity(n) @ uc
        norm_residual = _norm(residual)
        history.append(norm_residual)
        if norm_residual <= tolerance:
            converged = True
            break
        if iteration == max_iterations:
            break
        gamma += residual
        if not np.isfinite(gamma).all() or _norm(gamma) > RHO:
            raise NumericalConvergenceError("computed iterate left local ball")
    if not converged:
        raise NumericalConvergenceError(
            f"residual {history[-1]:.17g} exceeds {tolerance:.17g}")
    achieved_increment = q @ (_phi_minus_identity(gamma @ uc.T) @ uc)
    original_residual = _norm(displacement - achieved_increment)
    audit_limit = tolerance + 64.0 * np.finfo(float).eps * max(1, d) * delta
    if original_residual > audit_limit:
        raise NumericalConvergenceError("original-space residual gate failed")
    energy = _energy(gamma, t)
    return LocalControl(t, q, uc, dc, gamma, d, r, iteration, tuple(history),
                        original_residual, orthogonality_error,
                        projection_error, energy)


def solve_local_moments(statistics, *, duration=1.0, **kwargs):
    """Exact rational admission followed by conditioned numerical frame solve."""
    gate = diagnose_local_moments(statistics)
    if gate.status == "not_reachable":
        raise EndpointNotReachable(gate.reason)
    if gate.status != "admitted":
        raise OutsideProvedRegion(gate.reason)
    d, r = statistics.dimension, gate.rank
    if r == 0:
        u = np.empty((d, 0))
        displacement = np.empty((d, 0))
    else:
        # Exact column scaling avoids overflow due only to common large units.
        scales = [max(abs(row[j]) for row in gate.exact_basis) for j in range(r)]
        normalized = tuple(tuple(row[j] / scales[j] for j in range(r))
                           for row in gate.exact_basis)
        basis = _float_matrix(normalized, label="rational basis")
        condition = float(np.linalg.cond(basis))
        if not math.isfinite(condition) or condition > MAX_BASIS_CONDITION:
            raise NumericalRangeError("exact basis too ill-conditioned for binary64")
        u, _ = np.linalg.qr(basis, mode="reduced")
        difference = _float_matrix(gate.displacement_map,
                                   label="exact displacement map")
        displacement = difference @ u
        if gate.displacement_squared and _norm(displacement) == 0:
            raise NumericalRangeError("nonzero endpoint increment disappeared")
    try:
        result = solve_local_frames(u, displacement, duration=duration, **kwargs)
    except OutsideProvedRegion as exc:
        raise NumericalRangeError(
            "floating frame conversion exceeds an exact admitted radius") from exc
    result.exact_moment_gate = gate.as_dict()
    return result

