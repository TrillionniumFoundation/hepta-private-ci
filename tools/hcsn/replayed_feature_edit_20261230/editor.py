"""Readout compensation after full replay through a changed HCSN core.

No derivative, optimizer, or model activation is used. Constraints refer only
to the supplied replay rows. New-core replay is not a state migration proof.
"""
from dataclasses import dataclass
import math

import numpy as np


class EditRejected(ValueError):
    """The requested finite constraints do not meet the numerical contract."""

    def __init__(self, message, diagnostics=None):
        super().__init__(message)
        self.diagnostics = {} if diagnostics is None else diagnostics


@dataclass(frozen=True)
class Episode:
    """An entire numerical observation history, replayed from initial state."""

    identity: str
    inputs: np.ndarray
    elapsed: np.ndarray


def _matrix(value, name):
    raw = np.asarray(value)
    if raw.ndim != 2 or np.iscomplexobj(raw) or raw.dtype.kind not in "fiu":
        raise ValueError(name + " must be a real matrix")
    a = np.asarray(raw, dtype=np.float64)
    if not np.isfinite(a).all():
        raise ValueError(name + " must be finite")
    return a


def _scalar(value, name, positive=False):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(name + " must be a real scalar")
    result = float(value)
    if not math.isfinite(result) or result < 0 or (positive and result == 0):
        raise ValueError(name + " is outside the declared scalar domain")
    return result


def solve_replayed_readout(prior, features, targets, *, protected_rows,
                           storage_dtype="float32", rank_rtol=1e-11,
                           feasibility_atol=1e-9, storage_atol=2e-6,
                           storage_rtol=0., max_update_norm=10.):
    """Minimum-change equality fit in the retained singular subspace.

Rows of features are NEW-core features. Targets contain OLD-core outputs for
the first protected_rows rows and externally supplied edit targets thereafter.
The prior uses [outputs, features]. The stored candidate is independently
checked after float32/float64 conversion; infeasible constraints are rejected.
"""
    w, a, y = (_matrix(prior, "prior"), _matrix(features, "features"),
               _matrix(targets, "targets"))
    if (not len(a) or not a.shape[1] or not w.shape[0]
            or w.shape[1] != a.shape[1] or y.shape != (len(a), len(w))):
        raise ValueError("nonempty matching readout, feature and target shapes required")
    if type(protected_rows) is not int or not 0 <= protected_rows <= len(a):
        raise ValueError("protected_rows must partition the supplied rows")
    dtype = np.dtype(storage_dtype)
    if dtype not in (np.dtype("float32"), np.dtype("float64")):
        raise ValueError("float32 or float64 storage required")
    rank_rtol = _scalar(rank_rtol, "rank_rtol", True)
    if rank_rtol >= 1:
        raise ValueError("rank_rtol must be below one")
    feasibility_atol = _scalar(feasibility_atol, "feasibility_atol")
    storage_atol = _scalar(storage_atol, "storage_atol")
    storage_rtol = _scalar(storage_rtol, "storage_rtol")
    max_update_norm = _scalar(max_update_norm, "max_update_norm", True)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
            residual = y - a @ w.T
            u, s, vt = np.linalg.svd(a, full_matrices=False)
            keep = s > rank_rtol * s[0]
            rank = int(keep.sum())
            delta = (((residual.T @ u[:, keep]) / s[keep]) @ vt[keep]
                     if rank else np.zeros_like(w))
            fitted = w + delta
            incompatible = float(np.max(np.abs(a @ fitted.T - y)))
            diagnostics = {
                "rows": len(a), "protected_rows": protected_rows,
                "features": a.shape[1], "outputs": len(w), "rank": rank,
                "rank_rtol": rank_rtol, "storage_dtype": dtype.name,
                "retained_condition_number": float(s[0] / s[keep][-1]) if rank else None,
                "retained_inverse_gain": float(1 / s[keep][-1]) if rank else None,
                "feasibility_max_abs_residual": incompatible,
                "feasibility_atol": feasibility_atol,
                "storage_atol": storage_atol, "storage_rtol": storage_rtol,
                "generalization_evaluated": False,
            }
            if incompatible > feasibility_atol:
                raise EditRejected("new-core features cannot realize the requested rows", diagnostics)
            stored = np.array(fitted, dtype=dtype)
            actual = stored.astype(np.float64)
            error = a @ actual.T - y
            update_norm = float(np.linalg.norm(actual - w))
            diagnostics.update(
                stored_max_abs_residual=float(np.max(np.abs(error))),
                stored_protected_max_abs_residual=float(np.max(np.abs(error[:protected_rows]), initial=0.)),
                stored_edit_max_abs_residual=float(np.max(np.abs(error[protected_rows:]), initial=0.)),
                stored_update_frobenius_norm=update_norm,
                max_update_norm=max_update_norm,
            )
            if not np.isfinite(actual).all() or not math.isfinite(update_norm):
                raise EditRejected("nonfinite stored candidate or update norm", diagnostics)
            if update_norm > max_update_norm:
                raise EditRejected("stored candidate exceeds update budget", diagnostics)
            if np.any(np.abs(error) > storage_atol + storage_rtol * np.abs(y)):
                raise EditRejected("stored candidate exceeds replay residual budget", diagnostics)
    except (FloatingPointError, np.linalg.LinAlgError) as exc:
        raise EditRejected("arithmetic outside the declared solver profile") from exc
    stored.flags.writeable = False
    return stored, diagnostics


def replay(stem, episodes):
    """Run complete episodes and return every actual feature and output row."""
    episodes = tuple(episodes)
    identities = [e.identity for e in episodes]
    if any(not isinstance(i, str) or not i for i in identities) or len(set(identities)) != len(identities):
        raise ValueError("distinct nonempty episode identities required")
    features, outputs = [], []
    for episode in episodes:
        x = _matrix(episode.inputs, "episode inputs")
        raw_time = np.asarray(episode.elapsed)
        if np.iscomplexobj(raw_time) or raw_time.dtype.kind not in "fiu":
            raise ValueError("elapsed must be real")
        elapsed = np.asarray(raw_time, dtype=np.float64)
        if not len(x) or elapsed.shape != (len(x),) or not np.isfinite(elapsed).all():
            raise ValueError("one finite elapsed value per nonempty episode event required")
        state = stem.initial()
        for row, dt in zip(x, elapsed, strict=True):
            output, state, feature = stem.step(row, state, elapsed=float(dt))
            features.append(feature)
            outputs.append(output)
    d, p = stem.readout.shape[1], stem.readout.shape[0]
    return (np.asarray(features, dtype=np.float64).reshape(-1, d),
            np.asarray(outputs, dtype=np.float64).reshape(-1, p))


def propose(base, candidate_core, protected_episodes, edit_episodes, edit_targets, **options):
    """Return a new leased Stem without adopting it or reusing old-core state.

The encoder, output contract, backend and readout dimensions must match.
Targets must be supplied independently of this function. The call fits all
readout rows jointly; a caller must separately authorize and evaluate adoption.
"""
    if (base.encoder != candidate_core.encoder or base.contract != candidate_core.contract
            or base.backend != "numpy" or candidate_core.backend != "numpy"
            or base.readout.shape != candidate_core.readout.shape):
        raise ValueError("matching numeric encoder, contract, numpy backend and readout required")
    protected_episodes, edit_episodes = tuple(protected_episodes), tuple(edit_episodes)
    if set(e.identity for e in protected_episodes) & set(e.identity for e in edit_episodes):
        raise ValueError("protected and edit episodes must be disjoint")
    old_k, protected_targets = replay(base, protected_episodes)
    new_k, _ = replay(candidate_core, protected_episodes)
    new_x, _ = replay(candidate_core, edit_episodes)
    targets = _matrix(edit_targets, "edit_targets")
    if targets.shape != (len(new_x), base.readout.shape[0]):
        raise ValueError("edit targets must match the replayed edit rows")
    if "storage_dtype" in options and np.dtype(options["storage_dtype"]) != np.dtype("float32"):
        raise ValueError("leased Stem materializes float32 readouts")
    candidate, metrics = solve_replayed_readout(
        candidate_core.readout, np.vstack((new_k, new_x)),
        np.vstack((protected_targets, targets)), protected_rows=len(new_k), **options)
    result = candidate_core.replace_readout(candidate)
    metrics.update(base_core_id=base.core_id, candidate_core_id=candidate_core.core_id,
                   base_model_id=base.identity, candidate_model_id=result.identity,
                   full_replay_from_initial=True,
                   protected_feature_max_abs_drift=float(np.max(np.abs(new_k-old_k), initial=0.)),
                   model_activated=False)
    return result, metrics
