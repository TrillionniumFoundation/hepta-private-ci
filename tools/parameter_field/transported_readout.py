"""Repair an untied readout after recomputing a changed backbone's features.

The returned candidate is a finite-observation solution. Calling code must keep
the new backbone fixed, replay the stored candidate, and evaluate task quality.
"""

from dataclasses import dataclass
import numpy as np

from .observable_readout import ObservationMismatchError, solve_observable_readout


@dataclass(frozen=True)
class TransportedReadout:
    field: np.ndarray
    diagnostics: dict


def _matrix(value, name):
    array = np.asarray(value)
    if (array.ndim != 2 or min(array.shape) < 1
            or not np.issubdtype(array.dtype, np.number) or np.iscomplexobj(array)):
        raise ValueError(name + " must be a nonempty real numeric matrix")
    array = np.asarray(array, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError(name + " must be finite")
    return array


def _center(value):
    return value - value.mean(axis=1, keepdims=True)


def _log_softmax(scores):
    shifted = scores - scores.max(axis=1, keepdims=True)
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def transport_readout(anchor_before, anchor_after, base_field, *,
                      proposed_field=None, target_hidden=None,
                      target_log_probabilities=None, storage_dtype="float64",
                      rcond=None, require_consistent=True, atol=1e-8, rtol=1e-8):
    """Preserve old anchor probabilities in new, fixed feature coordinates.

The two anchor matrices contain the same observations in the same row order.
base_field has shape [vocabulary, old_width]. The proposed prior has shape
[vocabulary, new_width]; it is mandatory if the feature width changed. Optional
targets use the new coordinates and complete finite normalized log probabilities.

For old/new anchor features H0/H1, old field W0 and proposed field P, solve
H1 (C W).T = H0 (C W0).T, together with the optional target equations, closest
to P in Frobenius norm on the retained singular subspace. C centers vocabulary
rows. This differs from retaining H0 delta.T = 0 after the backbone has changed.

The output is rounded to the requested float32/float64 storage, lifted to float64,
then checked for centered-score residual. This is not native float32 GEMM replay.
Exact means within the declared numerical
tolerance. No tied embedding update, hidden-state migration, raw-input binding,
unobserved-task retention or deployment authorization is inferred here.
"""
    h0 = _matrix(anchor_before, "anchor_before")
    h1 = _matrix(anchor_after, "anchor_after")
    w0 = _matrix(base_field, "base_field")
    if h0.shape[0] != h1.shape[0] or w0.shape[1] != h0.shape[1] or w0.shape[0] < 2:
        raise ValueError("anchor rows or original readout dimensions disagree")
    if storage_dtype not in ("float32", "float64"):
        raise ValueError("storage_dtype must be float32 or float64")
    if proposed_field is None:
        if h0.shape[1] != h1.shape[1]:
            raise ValueError("a new-width proposed_field is required")
        prior = w0
    else:
        prior = _matrix(proposed_field, "proposed_field")
    if prior.shape != (w0.shape[0], h1.shape[1]):
        raise ValueError("proposed_field must use the new feature width")
    if (target_hidden is None) != (target_log_probabilities is None):
        raise ValueError("target hidden and complete log probabilities must be paired")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            old_scores = _center(h0 @ w0.T)
            hidden = h1
            log_probabilities = _log_softmax(old_scores)
            expected = old_scores
            target_rows = 0
            if target_hidden is not None:
                th = _matrix(target_hidden, "target_hidden")
                tlp = _matrix(target_log_probabilities, "target_log_probabilities")
                if th.shape[1] != h1.shape[1] or tlp.shape != (len(th), len(w0)):
                    raise ValueError("target dimensions disagree")
                target_rows = len(th)
                hidden = np.vstack((h1, th))
                log_probabilities = np.vstack((log_probabilities, tlp))
                expected = np.vstack((old_scores, _center(tlp)))
            solution = solve_observable_readout(
                hidden, log_probabilities, prior=prior, rcond=rcond,
                require_consistent=require_consistent, atol=atol, rtol=rtol)
            stored = solution.field.astype(storage_dtype)
            replay = _center(hidden @ stored.astype(np.float64).T)
            residual = replay - expected
            limit = float(atol) + float(rtol) * np.abs(expected)
            consistent = bool(np.all(np.abs(residual) <= limit))
            if require_consistent and not consistent:
                raise ObservationMismatchError("stored readout fails the transport tolerance")
            diagnostics = dict(solution.diagnostics)
            diagnostics.update({
                "anchor_rows": len(h0), "target_rows": target_rows,
                "old_width": h0.shape[1], "new_width": h1.shape[1],
                "storage_dtype": storage_dtype,
                "replay_compute_dtype": "float64",
                "native_storage_dtype_replay": storage_dtype == "float64",
                "before_repair_anchor_max_abs_drift": float(np.abs(
                    _center(h1 @ prior.T) - old_scores).max()),
                "stored_anchor_max_abs_residual": float(np.abs(residual[:len(h0)]).max()),
                "stored_target_max_abs_residual": (float(np.abs(residual[len(h0):]).max())
                                                   if target_rows else 0.0),
                "stored_consistent_at_tolerance": consistent,
                "stored_update_norm": float(np.linalg.norm(stored.astype(np.float64) - prior)),
                "protection_scope": "the supplied paired anchor observations",
                "backbone_must_remain_fixed": True,
            })
    except FloatingPointError as error:
        raise ValueError("numerical scale exceeds the transport profile") from error
    if not np.isfinite(stored).all():
        raise ValueError("stored field must be finite")
    stored.flags.writeable = False
    return TransportedReadout(stored, diagnostics)
