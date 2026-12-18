"""Fixed-path scalar inversion and protected frozen-feature edit candidates.

Only margin changes during inversion. Boundary prediction, physical parameters,
normalization and features must remain fixed when a candidate is evaluated.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.optimize import brentq

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))
from smooth_risk import SmoothRiskChannel


@dataclass(frozen=True)
class FixedPathProfile:
    times: tuple
    boundary: tuple
    drift: float
    sigma: float
    discount: float
    nodes: int
    time_nodes: int
    cutoff: float
    mass_tolerance: float
    minimum_gap: float


class FixedPathMarginCurve:
    """Own one fixed NumPy channel; every solve reuses its entry normalization."""

    def __init__(
        self,
        times,
        boundary,
        drift,
        sigma,
        *,
        discount,
        nodes=192,
        time_nodes=32,
        cutoff=4.0,
        mass_tolerance=1e-8,
        minimum_gap=1e-6,
    ):
        started = time.perf_counter()
        self._profile = FixedPathProfile(
            tuple(map(float, times)),
            tuple(map(float, boundary)),
            float(drift),
            float(sigma),
            float(discount),
            nodes,
            time_nodes,
            float(cutoff),
            float(mass_tolerance),
            float(minimum_gap),
        )
        self._channel = SmoothRiskChannel(**asdict(self._profile))
        self._identity = hashlib.sha256(
            json.dumps(asdict(self._profile), sort_keys=True, allow_nan=False).encode()
        ).hexdigest()
        self.construction_seconds = time.perf_counter() - started

    @property
    def profile(self):
        return self._profile

    @property
    def profile_identity(self):
        return self._identity

    @property
    def normalization(self):
        return self._channel.normalization

    def evaluate(self, margin):
        return self._channel.evaluate(margin)

    def solve(
        self,
        target,
        *,
        margin_bounds=(0.0, 1.5),
        probability_tolerance=1e-10,
        margin_xtol=1e-12,
        max_iterations=128,
    ):
        """Return an audited root candidate, including failures and real calls.

        Finite margin bounds are mandatory numerical/trust-domain assumptions.
        Probability residual, positivity and solver completion are all checked.
        No derivative estimate or BP optimization is used in the solve.
        """
        started = time.perf_counter()
        target = float(target)
        lower, upper = map(float, margin_bounds)
        if not math.isfinite(target) or not 0 < target < 1:
            raise ValueError("target must be strictly between zero and one")
        if (
            not all(
                math.isfinite(v)
                for v in (lower, upper, probability_tolerance, margin_xtol)
            )
            or not 0 <= lower < upper
        ):
            raise ValueError("finite nonnegative ordered margin bounds are required")
        if (
            probability_tolerance <= 0
            or margin_xtol <= 0
            or not isinstance(max_iterations, int)
            or max_iterations < 1
        ):
            raise ValueError(
                "positive tolerances and a positive integer budget are required"
            )
        cache, history = {}, []
        requests, calls, iterations = 0, 0, 0
        root, converged, error = None, False, None

        def objective(x):
            nonlocal requests, calls
            requests += 1
            x = float(x)
            if x not in cache:
                calls += 1
                try:
                    observed = self.evaluate(x)
                    cache[x] = observed.value
                    history.append(
                        {
                            "margin": x,
                            "risk": observed.value,
                            "residual": observed.value - target,
                            "unallocated_mass": observed.unallocated_mass,
                            "endpoint_tail_bound": observed.endpoint_tail_bound,
                        }
                    )
                except (ArithmeticError, ValueError) as failure:
                    history.append(
                        {
                            "margin": x,
                            "error_type": type(failure).__name__,
                            "error": str(failure),
                        }
                    )
                    raise
            return cache[x] - target

        try:
            left, right = objective(lower), objective(upper)
            if left < 0 or right > 0:
                raise ValueError(
                    "target is not bracketed inside the supplied margin limits"
                )
            root, info = brentq(
                objective,
                lower,
                upper,
                xtol=margin_xtol,
                rtol=4 * np.finfo(float).eps,
                maxiter=max_iterations,
                full_output=True,
                disp=False,
            )
            iterations = 0 if root in (lower, upper) else int(info.iterations)
            converged = bool(info.converged)
            residual = objective(root)
            if not converged:
                error = "root iteration budget exhausted"
            elif abs(residual) > probability_tolerance:
                error = "root step termination did not meet the probability residual"
            elif root <= 0:
                error = "an interior target requires a strictly positive margin"
        except (ArithmeticError, ValueError, RuntimeError) as failure:
            error = str(failure)
        if root is None and cache:
            root = min(cache, key=lambda value: abs(cache[value] - target))
        risk = cache.get(root)
        residual = None if risk is None else risk - target
        chi = self.normalization.survival_slope / (
            self.profile.sigma**2 * self.normalization.c_integral
        )
        return {
            "target": target,
            "margin": root,
            "risk": risk,
            "residual": residual,
            "accepted": bool(
                error is None
                and converged
                and root is not None
                and root > 0
                and residual is not None
                and abs(residual) <= probability_tolerance
            ),
            "solver_converged": converged,
            "error": error,
            "margin_bounds": [lower, upper],
            "probability_tolerance": probability_tolerance,
            "margin_xtol": margin_xtol,
            "iterations": iterations,
            "function_requests": requests,
            "channel_evaluations": calls,
            "normalization_reused": True,
            "profile_identity": self.profile_identity,
            "contact_quadratic_coefficient": chi,
            "contact_asymptotic_inverse_sensitivity": -1
            / (2 * math.sqrt(chi * (1 - target))),
            "seconds": time.perf_counter() - started,
            "history": history,
        }


def minimum_norm_edit(
    weights,
    features,
    target_margins,
    *,
    protected_rows=None,
    constraint_tolerance=1e-10,
    rank_rtol=None,
    maximum_update_norm=None,
):
    """Candidate for X delta=target-Xw, Z delta=0; never mutate input weights.

    SVD computes the least-norm candidate. Inconsistent shared targets, violated
    protection, nonfinite arithmetic or an update-budget breach are not adopted.
    Rank truncation is explicit and never substitutes for residual acceptance.
    """
    started = time.perf_counter()
    weights = np.array(weights, dtype=float, copy=True)
    features = np.atleast_2d(np.array(features, dtype=float, copy=True))
    targets = np.atleast_1d(np.array(target_margins, dtype=float, copy=True))
    if (
        weights.ndim != 1
        or weights.size == 0
        or features.ndim != 2
        or features.shape[1] != weights.size
        or features.shape[0] == 0
        or targets.shape != (features.shape[0],)
    ):
        raise ValueError("nonempty matching weight, feature and target shapes required")
    protected = (
        np.empty((0, weights.size))
        if protected_rows is None
        else np.asarray(protected_rows, dtype=float)
    )
    if protected.size == 0:
        protected = np.empty((0, weights.size))
    protected = np.atleast_2d(protected)
    if (
        protected.ndim != 2
        or protected.shape[1] != weights.size
        or not all(
            np.isfinite(v).all() for v in (weights, features, targets, protected)
        )
    ):
        raise ValueError(
            "all weights, constraints and targets must be finite and matching"
        )
    if not math.isfinite(constraint_tolerance) or constraint_tolerance <= 0:
        raise ValueError("constraint_tolerance must be positive and finite")
    if maximum_update_norm is not None and (
        not math.isfinite(maximum_update_norm) or maximum_update_norm < 0
    ):
        raise ValueError("maximum_update_norm must be finite and nonnegative")
    matrix = np.vstack((features, protected))
    relative_rank = (
        max(matrix.shape) * np.finfo(float).eps
        if rank_rtol is None
        else float(rank_rtol)
    )
    if not math.isfinite(relative_rank) or not 0 < relative_rank < 1:
        raise ValueError("rank_rtol must be in (0,1)")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        rhs = np.concatenate(
            (targets - features @ weights, np.zeros(protected.shape[0]))
        )
        left, singular, right = np.linalg.svd(matrix, full_matrices=False)
        threshold = relative_rank * singular[0]
        retained = singular > threshold
        delta = right[retained].T @ ((left[:, retained].T @ rhs) / singular[retained])
        proposed = weights + delta
        after = features @ proposed
        edit_residual = after - targets
        protected_delta = protected @ delta
        protected_actual_change = protected @ proposed - protected @ weights
        delta_norm = float(np.linalg.norm(delta))
    if not all(
        np.isfinite(value).all()
        for value in (
            delta,
            proposed,
            edit_residual,
            protected_delta,
            protected_actual_change,
        )
    ) or not math.isfinite(delta_norm):
        raise ArithmeticError("nonfinite SVD edit candidate")
    edit_error = float(np.max(np.abs(edit_residual)))
    protect_error = max(
        float(np.max(np.abs(protected_delta), initial=0)),
        float(np.max(np.abs(protected_actual_change), initial=0)),
    )
    feasible = (
        edit_error <= constraint_tolerance and protect_error <= constraint_tolerance
    )
    within_budget = maximum_update_norm is None or delta_norm <= maximum_update_norm
    error = None
    if not feasible:
        error = "shared edit and protection constraints are inconsistent at the declared tolerance"
    elif not within_budget:
        error = "minimum-norm candidate exceeds the supplied update budget"
    for array in (
        delta,
        proposed,
        after,
        edit_residual,
        protected_delta,
        protected_actual_change,
    ):
        array.setflags(write=False)
    return {
        "accepted": feasible and within_budget,
        "error": error,
        "proposed_weights": proposed,
        "delta": delta,
        "edited_margins": after,
        "edit_residual": edit_residual,
        "protected_delta": protected_delta,
        "protected_actual_change": protected_actual_change,
        "maximum_edit_residual": edit_error,
        "maximum_protection_residual": protect_error,
        "delta_norm": delta_norm,
        "maximum_update_norm": maximum_update_norm,
        "rank": int(retained.sum()),
        "rank_threshold": float(threshold),
        "rank_rtol": relative_rank,
        "singular_values": singular,
        "svd_calls": 1,
        "seconds": time.perf_counter() - started,
        "interpretation": "Frozen-feature candidate; unchanged provided rows only, no adoption or global retention claim.",
    }
