"""Exact-center transport preserving the original parent-centered ridge metric.

Equivalence is over real arithmetic; binary64 results require residual checks.
This is neither approximate clustering nor a canonical identity for all fields.
"""

import hashlib
import json
import math
import numbers

import numpy as np

from gaussian_decoupling_field import GaussianField


SCHEMA = "hepta.gaussian-exact-representation-transport.v1"
MAX_BASIS = 1024
MAX_ROWS = 262_144
MAX_ELEMENTS = 4_194_304
MAX_DENSE_WORK = 268_435_456


def _sha(field):
    return hashlib.sha256(field.to_json().encode()).hexdigest()


def _array(value, name, ndim):
    raw = np.asarray(value)
    if raw.ndim != ndim or raw.dtype.kind not in "iuf" or not raw.size or raw.size > MAX_ELEMENTS:
        raise ValueError(f"{name} has an invalid type, shape or size")
    result = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(result).all() or len(result) > MAX_ROWS:
        raise ValueError(f"{name} exceeds the finite row profile")
    return result


def _sum(values, name):
    try:
        total = math.fsum(map(float, values))
    except OverflowError as exc:
        raise ValueError(f"{name} is not representable") from exc
    if not math.isfinite(total):
        raise ValueError(f"{name} is not finite")
    return total


def _work(rows, columns):
    value = rows * columns * min(rows, columns)
    if rows * columns > MAX_ELEMENTS or value > MAX_DENSE_WORK:
        raise ValueError("matrix exceeds the dense SVD profile")
    return value


def _add_update(parent, delta):
    result = parent.copy()
    changed = delta != 0
    result[changed] += delta[changed]
    return result


def merge_exact_centers(parent):
    """Merge equal numeric center tuples, retaining first-occurrence group order."""
    if not isinstance(parent, GaussianField):
        raise ValueError("parent must be the shared GaussianField class")
    if len(parent.masses) > MAX_BASIS or parent.readout.shape[1] > MAX_BASIS:
        raise ValueError("parent exceeds the basis/output profile")
    grouped = {}
    for index, center in enumerate(parent.centers):
        grouped.setdefault(tuple(map(float, center)), []).append(index)
    centers, masses, readout, groups, variance = [], [], [], [], []
    q = np.zeros(len(parent.masses))
    mapping = [-1] * len(parent.masses)
    q_residual = 0.0
    for indices in grouped.values():
        mass = _sum(parent.masses[indices], "group mass")
        if mass == 0:
            continue
        probability = parent.masses[indices] / mass
        if np.any((parent.masses[indices] > 0) & (probability == 0)):
            raise ValueError("positive conditional mass underflows in the merged representation")
        with np.errstate(over="ignore", invalid="ignore"):
            mean = probability @ parent.readout[indices]
        if not np.isfinite(mean).all():
            raise ValueError("merged parent readout is not representable")
        group = len(groups)
        q[indices] = probability
        for index in indices:
            mapping[index] = group
        centers.append(parent.centers[indices[0]])
        masses.append(mass)
        readout.append(mean)
        groups.append(indices)
        variance.append(_sum(probability**2, "conditional squared mass"))
        q_residual = max(q_residual, abs(_sum(probability, "conditional mass") - 1))
    merged = GaussianField(centers, masses, readout, parent.ell2,
                           parent.sigma, parent.nu, parent.horizon)
    metadata = {
        "schema": SCHEMA, "parent_sha256": _sha(parent),
        "merged_parent_sha256": _sha(merged), "groups": groups,
        "all_original_groups": list(grouped.values()),
        "all_group_to_merged": [mapping[ids[0]] for ids in grouped.values()],
        "original_to_merged": mapping, "q_by_original": q.tolist(), "v": variance,
        "merged_masses": masses, "original_basis_count": len(parent.masses),
        "merged_basis_count": len(masses),
        "zero_mass_original_rows": np.flatnonzero(parent.masses == 0).tolist(),
        "discarded_zero_mass_rows": [i for i, group in enumerate(mapping) if group < 0],
        "conditional_mass_sum_max_abs_residual": q_residual,
        "grouping": "exact-binary64-numeric-equality-first-occurrence",
    }
    return merged, metadata


def fit_transported_readout(parent, inputs, targets, ridge, *, sample_weights=None,
                           protected_inputs=None, return_lift=True):
    """Solve the original global-mean objective through its transported metric."""
    if isinstance(ridge, (bool, np.bool_)) or not isinstance(ridge, numbers.Real):
        raise ValueError("ridge must be positive and finite")
    try:
        ridge = float(ridge)
    except (ValueError, OverflowError) as exc:
        raise ValueError("ridge is not representable") from exc
    if not math.isfinite(ridge) or ridge <= 0:
        raise ValueError("ridge must be positive and finite")
    if not isinstance(return_lift, bool):
        raise ValueError("return_lift must be a bool")
    merged, transport = merge_exact_centers(parent)
    x, y = _array(inputs, "inputs", 2), _array(targets, "targets", 2)
    n, groups, outputs = len(x), len(merged.masses), merged.readout.shape[1]
    if x.shape[1] != parent.centers.shape[1] or y.shape != (n, outputs):
        raise ValueError("training dimensions disagree")
    if n * groups > MAX_ELEMENTS:
        raise ValueError("training feature matrix exceeds the element profile")
    weights = np.ones(n) if sample_weights is None else _array(sample_weights, "weights", 1)
    if weights.shape != (n,) or (weights < 0).any():
        raise ValueError("weights must be nonnegative and paired with training rows")
    total = _sum(weights, "global weight")
    if total <= 0:
        raise ValueError("global weight must be positive")
    normalized = weights / total
    if np.any((weights > 0) & (normalized == 0)):
        raise ValueError("positive normalized sample weight underflows")
    scale = np.sqrt(normalized)[:, None]
    phi = merged.features(0.0, x)
    root_v = np.sqrt(np.asarray(transport["v"]))
    nullspace, protected_phi = np.eye(groups), None
    rank, tolerance, protection_svd, dense_work, rank_factor = 0, 0.0, 0, 0, 0
    if protected_inputs is not None:
        anchors = _array(protected_inputs, "protected inputs", 2)
        dense_work += _work(len(anchors), groups)
        protected_phi = merged.features(0.0, anchors)
        matrix = protected_phi * root_v[None, :]
        _, singular, vt = np.linalg.svd(matrix, full_matrices=len(matrix) < groups)
        rank_factor = max(len(anchors), len(parent.masses))
        tolerance = float(rank_factor * np.finfo(float).eps * singular[0])
        rank = int(np.sum(singular > tolerance))
        nullspace, protection_svd = vt[rank:].T, 1
    design = (scale * phi * root_v[None, :]) @ nullspace
    with np.errstate(over="ignore", invalid="ignore"):
        residual_target = scale * (y - phi @ merged.readout)
    if not np.isfinite(residual_target).all():
        raise ValueError("residual target is not representable")
    free, readout_svd = nullspace.shape[1], 0
    if free:
        dense_work += _work(n, free)
        if dense_work > MAX_DENSE_WORK:
            raise ValueError("combined protection/readout SVD work exceeds the profile")
        u, singular, vt = np.linalg.svd(design, full_matrices=False)
        coefficients = vt.T @ ((singular / (singular**2 + ridge))[:, None] * (u.T @ residual_target))
        readout_svd = 1
    else:
        coefficients = np.zeros((0, outputs))
    whitened_delta = nullspace @ coefficients
    delta = root_v[:, None] * whitened_delta
    candidate = merged.with_readout(_add_update(merged.readout, delta))
    original_delta = np.zeros_like(parent.readout)
    q = np.asarray(transport["q_by_original"])
    for group, indices in enumerate(transport["groups"]):
        original_delta[indices] = (q[indices] / root_v[group])[:, None] * whitened_delta[group]
    lifted_readout = _add_update(parent.readout, original_delta)
    lifted = parent.with_readout(lifted_readout) if return_lift else None
    if not np.isfinite(lifted_readout).all():
        raise ValueError("lifted readout is not representable")
    actual_delta = candidate.readout - merged.readout
    actual_original_delta = lifted_readout - parent.readout
    error = scale * (phi @ candidate.readout - y)
    stationarity = design.T @ (design @ coefficients - residual_target) + ridge * coefficients
    induced_squared = float(np.sum((actual_delta / root_v[:, None])**2))
    lifted_squared = float(np.sum(actual_original_delta**2))
    aggregated_lift = np.asarray([q[ids] @ lifted_readout[ids] for ids in transport["groups"]])
    protection_error = 0.0 if protected_phi is None else float(np.max(np.abs(protected_phi @ actual_delta)))
    data_loss = float(np.sum(error**2) / 2)
    report = {
        "solver": "exact-center-transport-global-mean-protected-ridge-svd-v1",
        "transport": transport, "training_rows": n, "total_weight": total,
        "outputs": outputs, "ridge": ridge, "protected_rank": rank,
        "protection_rank_tolerance": tolerance, "free_basis_dimension": free,
        "protection_rank_dimension_factor": rank_factor,
        "protection_rank_policy": "original-basis-dimension-times-eps-smax-v1",
        "protection_svd_count": protection_svd, "readout_svd_count": readout_svd,
        "dense_work_units": dense_work, "max_dense_work_units": MAX_DENSE_WORK,
        "work_unit_profile": "sum(rows*cols*min(rows,cols)) for performed SVDs; not FLOPs",
        "reduced_stationarity_l2": float(np.linalg.norm(stationarity)),
        "protected_merged_semantic_max_abs_change": protection_error,
        "weighted_data_half_mse": data_loss,
        "transported_update_squared_norm": induced_squared,
        "lifted_update_squared_norm": lifted_squared,
        "lift_penalty_abs_residual": abs(induced_squared - lifted_squared),
        "lifted_merged_readout_max_abs_residual": float(np.max(np.abs(aggregated_lift - candidate.readout))),
        "merged_update_roundtrip_max_abs": float(np.max(np.abs(actual_delta - delta))),
        "lift_update_roundtrip_max_abs": float(np.max(np.abs(actual_original_delta - original_delta))),
        "regularized_objective": data_loss + ridge * induced_squared / 2,
        "return_lift": return_lift, "neural_backward_calls": 0,
        "gradient_optimizer_steps": 0, "model_quality_evaluated": False,
        "equivalence_scope": "real arithmetic; binary64 residuals and numerical protection rank are reported",
    }
    json.dumps(report, allow_nan=False)
    return candidate, lifted, report
