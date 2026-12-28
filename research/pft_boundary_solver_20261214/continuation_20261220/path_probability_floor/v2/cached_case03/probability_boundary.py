"""Fixed-head probability boundaries with hard linear preservation.

This is a finite, ordinary float64 numerical reference, not an interval
implementation, a Transformer trainer, or an endpoint identification algorithm.
The writable vocabulary set must be nonempty and have a nonempty complement.
Rank thresholds and residuals are always returned; no numerical residual is
silently promoted to exact feasibility or real-model installation success.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np


def _real_array(value, name, ndim=2):
    raw = np.asarray(value)
    if np.iscomplexobj(raw):
        raise ValueError(f"{name} must be real")
    out = np.asarray(raw, dtype=np.float64)
    if out.ndim != ndim or not np.all(np.isfinite(out)):
        raise ValueError(f"{name} must be finite and have ndim={ndim}")
    return out


def _logsumexp(x, axis=1):
    shift = np.max(x, axis=axis, keepdims=True)
    out = shift + np.log(np.exp(x - shift).sum(axis=axis, keepdims=True))
    return np.squeeze(out, axis=axis)


def _logsoftmax(x):
    # Avoid subtracting an almost equal, large logsumexp from the logits.
    centered = x - np.max(x, axis=1, keepdims=True)
    return centered - np.log(np.exp(centered).sum(axis=1, keepdims=True))


def _group_parent(z, classes, other):
    # Keep the complement maximum and log-partition correction separate:
    # adding log(k) to a large absolute source logit can round it away.
    with np.errstate(over="raise", invalid="raise"):
        shift = np.max(z[:, other], axis=1, keepdims=True)
        grouped = np.column_stack((z[:, classes] - shift,
                                   _logsumexp(z[:, other] - shift)))
    if not np.all(np.isfinite(grouped)):
        raise FloatingPointError("parent grouping is not numerically representable")
    return grouped


def _spectral_coefficients(singular_values, coefficients, regularization):
    """Evaluate c*s/(s*s+lambda) without squaring large or tiny singular values."""
    s = singular_values
    if regularization == 0:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = coefficients / s[:, None]
    else:
        # Powers of two retain the denominator scale even when s*s itself
        # cannot be represented. No regularizer, jitter or rank change occurs.
        sm, se = np.frexp(s)
        cm, ce = np.frexp(coefficients)
        lm, le = math.frexp(regularization)
        exponent = np.maximum(2 * se, le)
        denominator = (np.ldexp(sm * sm, 2 * se - exponent)
                       + np.ldexp(np.full_like(sm, lm), le - exponent))
        mantissa = cm * sm[:, None] / denominator[:, None]
        with np.errstate(over="raise", invalid="raise"):
            result = np.ldexp(mantissa, ce + se[:, None] - exponent[:, None])
    if not np.all(np.isfinite(result)):
        raise FloatingPointError("spectral coefficients are not representable")
    return result


def _half_squared_norm(values):
    """Compute energy without overflowing intermediate coordinate squares."""
    scale = float(np.max(np.abs(values), initial=0.0))
    if scale == 0:
        return 0.0
    if not np.isfinite(scale):
        raise FloatingPointError("nonfinite energy input")
    mantissa, exponent = math.frexp(scale)
    factor = float(np.sum((values / scale) ** 2)) * mantissa * mantissa / 2.0
    try:
        energy = math.ldexp(factor, 2 * exponent)
    except OverflowError as error:
        raise FloatingPointError("energy is not representable") from error
    if not np.isfinite(energy):
        raise FloatingPointError("nonfinite energy")
    return energy


def _classes(classes, vocab):
    raw = np.asarray(classes)
    if raw.ndim != 1 or raw.dtype.kind not in "iu":
        raise ValueError("writable must contain integer class indices")
    out = raw.astype(np.int64)
    if len(out) == 0 or len(out) >= vocab or len(np.unique(out)) != len(out):
        raise ValueError("writable must be a nonempty proper set without duplicates")
    if np.min(out) < 0 or np.max(out) >= vocab:
        raise ValueError("writable class outside vocabulary")
    complement = np.ones(vocab, dtype=bool)
    complement[out] = False
    return out, complement


@dataclass(frozen=True)
class ProbabilityBoundary:
    writable: np.ndarray
    parent_group_logits: np.ndarray
    target_group_log_probabilities: np.ndarray
    logit_target: np.ndarray
    irreducible_forward_kl: np.ndarray

    def diagnostics(self, actual_writable_logit_increment):
        """Return full forward-KL decomposition and its analytic residual bounds.

        The frozen-complement identity requires actual nonwritable logits to be
        unchanged. For generic installation error use a full-vocabulary readback.
        """
        inc = _real_array(actual_writable_logit_increment, "increment")
        if inc.shape != self.logit_target.shape:
            raise ValueError("increment shape mismatch")
        actual = self.parent_group_logits.copy()
        actual[:, :-1] += inc
        logp = _logsoftmax(actual)
        q = np.exp(self.target_group_log_probabilities)
        group_kl = np.sum(q * (self.target_group_log_probabilities - logp), axis=1)
        # Use realized grouped log-odds: rounded construction alone must not
        # be promoted to an exactly satisfied probability boundary.
        e = (actual[:, :-1] - actual[:, -1:]
             - (self.target_group_log_probabilities[:, :-1]
                - self.target_group_log_probabilities[:, -1:]))
        extended = np.column_stack((e, np.zeros(len(e))))
        oscillation = np.ptp(extended, axis=1)
        l2_bound = np.sum(e * e, axis=1) / 4.0
        range_bound = oscillation * oscillation / 8.0
        bound = np.minimum(l2_bound, range_bound)
        if not all(np.all(np.isfinite(v)) for v in
                   (actual, logp, group_kl, e, l2_bound, range_bound, bound,
                    self.irreducible_forward_kl + group_kl,
                    self.irreducible_forward_kl + bound)):
            raise FloatingPointError("nonfinite probability diagnostic")
        return {
            "group_forward_kl": group_kl,
            "full_forward_kl": self.irreducible_forward_kl + group_kl,
            "irreducible_forward_kl": self.irreducible_forward_kl.copy(),
            "logit_residual": e,
            "group_kl_l2_upper_bound": l2_bound,
            "group_kl_oscillation_upper_bound": range_bound,
            "full_kl_upper_bound": self.irreducible_forward_kl + bound,
            "arbitrary_label_absolute_nll_change_bound": oscillation,
            "arithmetic": "ordinary_float64_diagnostic",
        }


def distribution_boundary(parent_logits, target_log_probabilities, writable):
    """Project a positive target distribution onto a partial-vocabulary family.

    target_log_probabilities must be finite log probabilities normalized within
    1e-11. Admitted values are deterministically renormalized by centered
    logsoftmax before constructing the target. Raw teacher logits require
    explicit normalization first.
    The function preserves target masses on writable classes and on the entire
    complement, and records the irreducible complement conditional-law KL.
    """
    z = _real_array(parent_logits, "parent_logits")
    logq = _real_array(target_log_probabilities, "target_log_probabilities")
    if z.shape != logq.shape or z.shape[0] == 0 or z.shape[1] < 2:
        raise ValueError("incompatible or empty distributions")
    classes, other = _classes(writable, z.shape[1])
    if np.max(np.abs(_logsumexp(logq))) > 1e-11:
        raise ValueError("target log probabilities must be normalized")
    # An accepted near-normalized mass must not enter a KL identity unchanged.
    logq = _logsoftmax(logq)
    logq_rest = _logsumexp(logq[:, other])
    grouped_z = _group_parent(z, classes, other)
    grouped_q = np.column_stack((logq[:, classes], logq_rest))
    target = (logq[:, classes] - logq_rest[:, None]) - (
        grouped_z[:, :-1] - grouped_z[:, -1:]
    )
    conditional_difference = _logsoftmax(logq[:, other]) - _logsoftmax(z[:, other])
    floor = np.sum(np.exp(logq[:, other]) * conditional_difference, axis=1)
    if not np.all(np.isfinite(target)) or not np.all(np.isfinite(floor)):
        raise FloatingPointError("boundary arithmetic overflowed")
    return ProbabilityBoundary(classes, grouped_z, grouped_q, target, floor)


def token_probability_boundary(parent_logits, targets, writable, probabilities):
    """Set each target-token probability, preserving all other relative odds.

    Unlike probability-one constraints, every probability strictly between zero
    and one gives a finite boundary. Each target must belong to writable.
    Non-target writable classes receive zero prescribed logit increment.
    """
    z = _real_array(parent_logits, "parent_logits")
    if z.shape[0] == 0 or z.shape[1] < 2:
        raise ValueError("empty parent logits")
    classes, other = _classes(writable, z.shape[1])
    targets = np.asarray(targets)
    if targets.shape != (len(z),) or targets.dtype.kind not in "iu":
        raise ValueError("targets must be integer indices, one per row")
    probs = _real_array(probabilities, "probabilities", ndim=1)
    if probs.shape != (len(z),) or np.any(probs <= 0) or np.any(probs >= 1):
        raise ValueError("target probabilities must lie strictly inside (0,1)")
    mapping = {int(c): i for i, c in enumerate(classes)}
    if any(int(t) not in mapping for t in targets):
        raise ValueError("every target must be writable")
    grouped_z = _group_parent(z, classes, other)
    grouped_logp = _logsoftmax(grouped_z)
    desired = grouped_logp.copy()
    boundary = np.zeros((len(z), len(classes)))
    for i, target in enumerate(targets):
        slot = mapping[int(target)]
        mask = np.arange(len(classes) + 1) != slot
        log_other_probability = _logsumexp(grouped_logp[i:i+1, mask])[0]
        log_scale = np.log1p(-probs[i]) - log_other_probability
        desired[i] += log_scale
        desired[i, slot] = np.log(probs[i])
        other_logits = grouped_z[i, mask]
        other_maximum = np.max(other_logits)
        parent_log_odds = (grouped_z[i, slot] - other_maximum
                           - np.log(np.exp(other_logits - other_maximum).sum()))
        boundary[i, slot] = (
            np.log(probs[i]) - np.log1p(-probs[i])
            - parent_log_odds
        )
    if not np.all(np.isfinite(boundary)) or not np.all(np.isfinite(desired)):
        raise FloatingPointError("boundary arithmetic overflowed")
    return ProbabilityBoundary(classes, grouped_z, desired, boundary, np.zeros(len(z)))


@dataclass(frozen=True)
class ProtectedDecomposition:
    hidden: np.ndarray
    preservation: np.ndarray
    metric: np.ndarray
    cholesky: np.ndarray
    null_basis: np.ndarray
    left: np.ndarray
    singular_values: np.ndarray
    right: np.ndarray
    preservation_rank: int
    target_rank: int
    preservation_cutoff: float
    target_cutoff: float

    def solve(self, target, regularization=0.0):
        """Constrained least squares and minimum-metric-norm selection.

        regularization=0 uses the disclosed numerical SVD rank. Positive values
        solve ridge only within that same disclosed subspace. Original hidden
        and preservation residuals are recomputed from the returned increment.
        """
        r = _real_array(target, "target")
        if r.shape[0] != self.hidden.shape[0]:
            raise ValueError("target row mismatch")
        lam = float(regularization)
        if not np.isfinite(lam) or lam < 0:
            raise ValueError("regularization must be finite and nonnegative")
        coeff = self.left.T @ r
        s = self.singular_values
        spectral = _spectral_coefficients(s, coeff, lam)
        reduced = self.right.T @ spectral
        white = self.null_basis @ reduced
        update = np.linalg.solve(self.cholesky.T, white)
        residual = self.hidden @ update - r
        keep = self.preservation @ update
        # Re-evaluate the returned increment through the metric factor. This is
        # an ordinary floating diagnostic, not an outward bound for the real Q.
        energy = _half_squared_norm(self.cholesky.T @ update)
        if not all(np.all(np.isfinite(v)) for v in (update, residual, keep, energy)):
            raise FloatingPointError("nonfinite solve result")
        return {
            "increment": update,
            "target_residual": residual,
            "preservation_residual": keep,
            "energy": energy,
            "energy_scope": "returned_increment_cholesky_metric_float64",
            "regularization": lam,
            "numerical_target_rank": self.target_rank,
            "numerical_preservation_rank": self.preservation_rank,
            "target_cutoff": self.target_cutoff,
            "preservation_cutoff": self.preservation_cutoff,
            "arithmetic": "ordinary_float64_diagnostic",
        }

    def solve_budget(self, target, energy_budget, relative_tolerance=1e-12, max_steps=120):
        """Select lambda using the spectral energy law, reusing one SVD.

        Returns a feasible-side candidate for the numerical energy budget.
        It does not prove interval feasibility or minimize cross-entropy.
        """
        r = _real_array(target, "target")
        if r.shape[0] != self.hidden.shape[0]:
            raise ValueError("target row mismatch")
        budget = float(energy_budget)
        if not np.isfinite(budget) or budget < 0:
            raise ValueError("energy budget must be finite and nonnegative")
        if not (0 < relative_tolerance < 1) or int(max_steps) != max_steps or max_steps < 1:
            raise ValueError("invalid budget-search tolerance or iteration count")
        if budget == 0:
            zero = self.solve(np.zeros_like(r), 0.0)
            zero["target_residual"] = -r.copy()
            zero["regularization"] = None
            zero.update(budget_status="zero_budget", budget_iterations=0)
            return zero
        zero = self.solve(r, 0.0)
        if zero["energy"] <= budget:
            zero.update(budget_status="unconstrained_solution", budget_iterations=0)
            return zero
        coefficients = self.left.T @ r
        singular_values = self.singular_values
        def energy(lam):
            return _half_squared_norm(_spectral_coefficients(
                singular_values, coefficients, lam))
        largest = float(np.max(singular_values, initial=0.0))
        m, exponent = math.frexp(largest)
        try:
            natural_scale = math.ldexp(m * m, 2 * exponent)
        except OverflowError:
            natural_scale = np.finfo(float).max
        lo, hi, bracket_steps = 0.0, max(np.nextafter(0.0, 1.0), natural_scale), 0
        while energy(hi) > budget:
            if hi >= np.finfo(float).max:
                raise FloatingPointError("could not bracket a representable multiplier")
            hi = (float(np.finfo(float).max) if hi > np.finfo(float).max / 2
                  else hi * 2.0)
            bracket_steps += 1
            if not np.isfinite(hi) or bracket_steps >= 1024:
                raise FloatingPointError("could not bracket energy budget")
        precision_limited = False
        for step in range(int(max_steps)):
            mid = lo + (hi - lo) / 2.0
            if mid == lo or mid == hi:
                precision_limited = True
                break
            if energy(mid) > budget:
                lo = mid
            else:
                hi = mid
            if (hi - lo) / hi <= relative_tolerance:
                break
        result = self.solve(r, hi)
        corrections = 0
        while result["energy"] > budget and corrections < 16:
            hi = float(np.nextafter(hi * (1 + 16 * np.finfo(float).eps), np.inf))
            if not np.isfinite(hi):
                raise FloatingPointError("no finite feasible-side multiplier")
            result = self.solve(r, hi)
            corrections += 1
        if result["energy"] > budget:
            raise FloatingPointError("returned increment exceeds its energy budget")
        converged = (hi - lo) / hi <= relative_tolerance
        result.update(
            budget_status=("spectral_bisection" if converged
                           else "spectral_bisection_precision_limit" if precision_limited
                           else "spectral_bisection_iteration_limit"),
            budget_iterations=step + 1,
            budget_bracket_steps=bracket_steps,
            budget_search_converged=converged,
            budget_feasibility_corrections=corrections,
            energy_budget=budget,
            bracket=(lo, hi),
        )
        return result


def decompose_protected(hidden, preservation, metric=None, relative_rank_cutoff=None):
    """Whiten a positive metric, find the keep null space, and factor H there."""
    h = _real_array(hidden, "hidden")
    p = _real_array(preservation, "preservation")
    if h.shape[0] == 0 or h.shape[1] == 0 or p.shape[1] != h.shape[1]:
        raise ValueError("incompatible feature matrices")
    d = h.shape[1]
    q = np.eye(d) if metric is None else _real_array(metric, "metric")
    if q.shape != (d, d) or not np.array_equal(q, q.T):
        raise ValueError("metric must be exactly symmetric with correct shape")
    chol = np.linalg.cholesky(q)
    hw = np.linalg.solve(chol, h.T).T
    pw = np.linalg.solve(chol, p.T).T
    rcond = np.finfo(float).eps * max(1, *h.shape, *p.shape)
    if relative_rank_cutoff is not None:
        rcond = float(relative_rank_cutoff)
        if not np.isfinite(rcond) or not 0 <= rcond < 1:
            raise ValueError("relative rank cutoff must lie in [0,1)")
    if len(p):
        # Tall panels require all right vectors, not an unused m-by-m left U.
        _, sp, vp = np.linalg.svd(pw, full_matrices=(pw.shape[0] < d))
        pcut = rcond * float(sp[0]) if len(sp) else 0.0
        rankp = int(np.count_nonzero(sp > pcut))
        null = vp[rankp:].T
    else:
        pcut, rankp, null = 0.0, 0, np.eye(d)
    left, sv, right = np.linalg.svd(hw @ null, full_matrices=False)
    hcut = rcond * float(sv[0]) if len(sv) else 0.0
    rankh = int(np.count_nonzero(sv > hcut))
    return ProtectedDecomposition(
        h.copy(), p.copy(), q.copy(), chol, null,
        left[:, :rankh], sv[:rankh], right[:rankh],
        rankp, rankh, pcut, hcut,
    )
