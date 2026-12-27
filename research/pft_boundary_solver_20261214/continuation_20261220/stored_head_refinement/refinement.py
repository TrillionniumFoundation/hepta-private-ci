"""Continuous measured-error correction followed by ordinary F32 storage.

This module imports no torch and executes no model. The supplied observer must
return the complete vocabulary, using the registered layout and operator.
"""

import hashlib
import time

import numpy as np


def finite(value, name, dtype=np.float64):
    raw = np.asarray(value)
    if np.iscomplexobj(raw):
        raise ValueError(name + " must be real")
    out = np.asarray(raw, dtype=dtype)
    if not np.isfinite(out).all():
        raise ValueError(name + " must be finite")
    return out


def row_digest(rows):
    return hashlib.sha256(np.asarray(rows).tobytes()).hexdigest()


def log_probabilities(logits):
    x = finite(logits, "logits")
    if x.ndim != 2 or not x.size:
        raise ValueError("logits must be a nonempty matrix")
    centered = x - x.max(axis=1, keepdims=True)
    return centered - np.log(np.exp(centered).sum(axis=1, keepdims=True))


def protection_metrics(parent, candidate, labels, writable):
    old_raw, new_raw = np.asarray(parent), np.asarray(candidate)
    labels = np.asarray(labels)
    if old_raw.ndim != 2 or not old_raw.size or old_raw.shape != new_raw.shape or labels.shape != (len(old_raw),) or labels.dtype.kind not in "iu":
        raise ValueError("protection observation shapes or labels differ")
    if np.any(labels < 0) or np.any(labels >= old_raw.shape[1]):
        raise ValueError("protection label outside vocabulary")
    other = np.ones(old_raw.shape[1], dtype=bool)
    other[writable] = False
    parts, nonwritable_drift = [], 0.0
    # Stream rows only. Every normalization and KL still uses the full V.
    for start in range(0, len(labels), 16):
        old, new = finite(old_raw[start:start + 16], "parent logits"), finite(new_raw[start:start + 16], "candidate logits")
        batch_labels = labels[start:start + 16]
        lp, lq = log_probabilities(old), log_probabilities(new)
        old_nll, new_nll = -lp[np.arange(len(old)), batch_labels], -lq[np.arange(len(old)), batch_labels]
        difference = new - old
        nonwritable_drift = max(nonwritable_drift, float(np.max(np.abs(difference[:, other]), initial=0.0)))
        parts.append((old_nll, new_nll, np.max(np.abs(difference), axis=1),
            np.sum(np.exp(lp) * (lp - lq), axis=1), old.argmax(1), new.argmax(1)))
    old_nll, new_nll, drift, kl, old_top1, new_top1 = [np.concatenate([part[i] for part in parts]) for i in range(6)]
    change = new_nll - old_nll
    return {"rows": len(labels), "max_logit_drift": float(drift.max()),
            "row_max_logit_drift": drift.tolist(),
            "parent_mean_nll": float(old_nll.mean()), "candidate_mean_nll": float(new_nll.mean()),
            "max_abs_nll_change": float(np.abs(change).max()), "nll_changes": change.tolist(),
            "mean_nll_change": float(change.mean()),
            "top1_changes": int(np.count_nonzero(old_top1 != new_top1)),
            "parent_top1": old_top1.tolist(), "candidate_top1": new_top1.tolist(),
            "forward_kl": kl.tolist(), "mean_forward_kl": float(kl.mean()),
            "max_nonwritable_logit_drift": nonwritable_drift,
            "actual_full_vocabulary_logits_sha256": row_digest(new_raw), "metric_row_block": 16}


def passes(metrics, gate):
    return (metrics["max_logit_drift"] <= gate["max_logit_drift"]
            and metrics["top1_changes"] == gate["top1_changes"]
            and metrics["max_abs_nll_change"] <= gate["max_abs_nll_change"])


def correction_operator(protection, relative_rank_cutoff=1e-12):
    p = finite(protection, "protection")
    if p.ndim != 2 or not p.size or p.shape[0] > p.shape[1]:
        raise ValueError("protection must be a nonempty wide matrix")
    if not np.isfinite(relative_rank_cutoff) or not 0 <= relative_rank_cutoff < 1:
        raise ValueError("invalid fixed rank cutoff")
    left, singular, right = np.linalg.svd(p, full_matrices=False)
    cutoff = relative_rank_cutoff * float(singular[0])
    rank = int(np.count_nonzero(singular > cutoff))
    metadata = {"rank": rank, "rows": p.shape[0], "dimension": p.shape[1],
                "relative_rank_cutoff": relative_rank_cutoff, "absolute_rank_cutoff": cutoff,
                "singular_values": singular.tolist(), "full_row_rank": rank == p.shape[0]}
    if rank != p.shape[0]:
        return None, metadata
    operator = -(right.T / singular) @ left.T
    if not np.isfinite(operator).all():
        raise FloatingPointError("nonfinite continuous correction operator")
    return operator, metadata


def refine_rows(protection, parent_rows, initial_rows, writable, parent_logits,
                labels, observe, gate, max_attempts=4, relative_rank_cutoff=1e-12):
    """Select by the protection fit gate only; no target/retention input exists."""
    p = finite(protection, "protection")
    parent = finite(parent_rows, "parent rows", np.float32)
    initial = finite(initial_rows, "initial rows", np.float32)
    columns = np.asarray(writable)
    reference = finite(parent_logits, "parent logits", np.float32)
    if parent.ndim != 2 or initial.shape != parent.shape or p.ndim != 2 or p.shape[1] != parent.shape[1]:
        raise ValueError("incompatible row/feature shapes")
    if reference.ndim != 2 or reference.shape[0] != p.shape[0]:
        raise ValueError("incompatible full-vocabulary parent observations")
    if columns.ndim != 1 or columns.dtype.kind not in "iu" or len(columns) != len(parent) or len(np.unique(columns)) != len(columns):
        raise ValueError("invalid fixed writable columns")
    if len(columns) == 0 or np.any(columns < 0) or np.any(columns >= reference.shape[1]):
        raise ValueError("writable columns outside vocabulary")
    if int(max_attempts) != max_attempts or not 0 <= max_attempts <= 4:
        raise ValueError("at most four predeclared attempts are allowed")
    factor_started = time.monotonic()
    operator, factor = correction_operator(p, relative_rank_cutoff)
    factor["wall_seconds"] = time.monotonic() - factor_started
    current, states, attempts, observations = initial.copy(), [], [], []
    seen = set()

    def evaluate(rows, step):
        started = time.monotonic()
        raw = np.asarray(observe(rows.copy()))
        if raw.dtype != np.float32 or raw.shape != reference.shape or not np.isfinite(raw).all():
            raise ValueError("observer must return finite full-vocabulary F32 logits")
        measured = raw.copy()
        metrics = protection_metrics(reference, measured, labels, columns)
        update = rows.astype(np.float64).T - parent.astype(np.float64).T
        added = rows.astype(np.float64).T - initial.astype(np.float64).T
        residual = p @ update
        state = {"step": step, "stored_rows_sha256": row_digest(rows),
                 "complete_logits_sha256": row_digest(measured), "protection": metrics,
                 "fit_passed": passes(metrics, gate),
                 "stored_parent_increment_energy": float(np.sum(update ** 2) / 2),
                 "additional_stored_correction_energy": float(np.sum(added ** 2) / 2),
                 "real_P_residual_max_abs": float(np.abs(residual).max()),
                 "real_P_residual_frobenius": float(np.linalg.norm(residual)),
                 "written_measured_error_max_abs": float(np.abs(measured[:, columns].astype(np.float64) - reference[:, columns]).max()),
                 "observation_seconds": time.monotonic() - started}
        states.append(state)
        observations.append(measured)
        seen.add(state["stored_rows_sha256"])
        return measured, state

    actual, state = evaluate(current, 0)
    status = "initial_fit_passed" if state["fit_passed"] else "rank_refused" if operator is None else "attempt_limit"
    if not state["fit_passed"] and operator is not None:
        for step in range(1, int(max_attempts) + 1):
            correction_started = time.monotonic()
            error = actual[:, columns].astype(np.float64) - reference[:, columns].astype(np.float64)
            delta = operator @ error
            if not np.isfinite(delta).all():
                raise FloatingPointError("nonfinite continuous correction")
            proposed = current.astype(np.float64) + delta.T
            rounded = proposed.astype(np.float32)
            if not np.isfinite(rounded).all():
                raise FloatingPointError("nonfinite rounded head rows")
            effective = rounded.astype(np.float64).T - current.astype(np.float64).T
            rounding = effective - delta
            cancellation = p @ delta + error
            proposal_digest = row_digest(rounded)
            attempt = {"attempt": step, "continuous_delta": delta, "effective_delta": effective,
                       "rounded_rows": rounded.copy(),
                       "continuous_delta_energy": float(np.sum(delta ** 2) / 2),
                       "effective_delta_energy": float(np.sum(effective ** 2) / 2),
                       "rounding_error_frobenius": float(np.linalg.norm(rounding)),
                       "P_rounding_max_abs": float(np.abs(p @ rounding).max()),
                       "continuous_cancellation_max_abs": float(np.abs(cancellation).max()),
                       "rounded_rows_sha256": proposal_digest,
                       "correction_seconds": time.monotonic() - correction_started}
            attempts.append(attempt)
            if proposal_digest in seen:
                status = "rounding_stagnation" if np.array_equal(rounded.view(np.uint32), current.view(np.uint32)) else "repeated_stored_state"
                attempt["not_observed_again"] = status
                break
            previous, previous_rows = actual, current
            current = rounded
            actual, state = evaluate(current, step)
            epsilon_change = ((actual[:, columns].astype(np.float64) - p @ current.astype(np.float64).T)
                              - (previous[:, columns].astype(np.float64) - p @ previous_rows.astype(np.float64).T))
            new_error = actual[:, columns].astype(np.float64) - reference[:, columns].astype(np.float64)
            attempt["ordinary_F64_error_identity_max_residual"] = float(np.abs(new_error - cancellation - p @ rounding - epsilon_change).max())
            if state["fit_passed"]:
                status = "corrected_fit_passed"
                break
    return {"status": status, "factorization": factor, "states": states, "attempts": attempts,
            "selected_rows": current, "initial_logits": observations[0], "selected_logits": actual,
            "selected_step": states[-1]["step"], "selected_fit_passed": states[-1]["fit_passed"],
            "correction_attempts": len(attempts), "head_observations_excluding_parent": len(observations),
            "selection_uses_only_protection": True, "no_guaranteed_F32_contraction": True}
