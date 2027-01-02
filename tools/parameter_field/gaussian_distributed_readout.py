"""Data-shard QR aggregation for one frozen Gaussian readout objective.

Rows are sorted by typed sample ID; shards by their ID tuples; merges are a
sequential left fold. No rank truncation is performed. Payloads are canonical
JSON headers plus row-major little-endian binary64 R matrices. QR does not
authenticate raw data. This profile does not promise cross-BLAS bit identity.
"""

from dataclasses import dataclass
import hashlib
import json
import math
import numbers

import numpy as np

from gaussian_decoupling_field import GaussianField


SCHEMA = "hepta.gaussian-readout-qr-shard.v1"
MAX_ROWS = 262_144
MAX_SHARDS = 256
MAX_COLUMNS = 1024
MAX_ELEMENTS = 4_194_304
MAX_DENSE_WORK = 268_435_456
MAX_PAYLOAD_BYTES = 64 * 1024 * 1024


def _parent(field):
    if not isinstance(field, GaussianField):
        raise ValueError("a GaussianField parent is required")
    return hashlib.sha256(field.to_json().encode("utf-8")).hexdigest()


def _ids(values):
    try:
        count = len(values)
    except TypeError as exc:
        raise ValueError("sample IDs must be a bounded sequence") from exc
    if isinstance(values, (str, bytes)) or count > MAX_ROWS:
        raise ValueError("invalid sample-ID collection")
    result = []
    for value in values:
        if isinstance(value, str) and value:
            key = "s:" + value
        elif isinstance(value, numbers.Integral) and not isinstance(value, (bool, np.bool_)):
            key = "i:" + str(int(value))
        else:
            raise ValueError("sample IDs must be nonempty strings or integers")
        if len(key.encode("utf-8")) > 256:
            raise ValueError("sample ID exceeds the byte limit")
        result.append(key)
    if len(set(result)) != len(result):
        raise ValueError("duplicate sample IDs")
    return tuple(result)


def _array(value, name, ndim):
    raw = np.asarray(value)
    if raw.ndim != ndim or raw.dtype.kind not in "iuf" or raw.size > MAX_ELEMENTS:
        raise ValueError(f"{name} has an invalid shape, type or size")
    result = np.array(raw, dtype=np.float64, copy=True)
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must be finite")
    return result


def _work(rows, cols):
    work = rows * cols * min(rows, cols)
    if cols > MAX_COLUMNS or rows * cols > MAX_ELEMENTS or work > MAX_DENSE_WORK:
        raise ValueError("matrix exceeds the dense-QR/SVD work profile")
    return work


def _weight_sum(values):
    try:
        total = math.fsum(map(float, values))
    except OverflowError as exc:
        raise ValueError("total weight is outside the finite profile") from exc
    if not math.isfinite(total):
        raise ValueError("total weight is outside the finite profile")
    return total


@dataclass(frozen=True)
class ReadoutShard:
    parent_sha256: str
    sample_ids: tuple
    total_weight: float
    qr: np.ndarray
    schema: str = SCHEMA

    def to_payload(self):
        header = json.dumps({"schema": self.schema, "parent": self.parent_sha256,
                             "sample_ids": self.sample_ids, "weight": self.total_weight,
                             "shape": self.qr.shape}, sort_keys=True,
                            separators=(",", ":"), allow_nan=False).encode("utf-8")
        return header + b"\n" + np.asarray(self.qr, dtype="<f8").tobytes(order="C")


def make_readout_shard(field, inputs, targets, sample_ids, weights=None):
    """Compute one full weighted augmented QR; no local normalization or fit."""
    parent = _parent(field)
    ids = _ids(sample_ids)
    x, y = _array(inputs, "inputs", 2), _array(targets, "targets", 2)
    n, k, outputs = len(x), len(field.masses), field.readout.shape[1]
    if x.shape != (len(ids), field.centers.shape[1]) or y.shape != (n, outputs):
        raise ValueError("sample, input or target dimensions disagree")
    _work(n, k + outputs)
    weight = np.ones(n) if weights is None else _array(weights, "weights", 1)
    if weight.shape != (n,) or (weight < 0).any():
        raise ValueError("weights must be nonnegative and paired with rows")
    total = _weight_sum(weight)
    order = sorted(range(n), key=ids.__getitem__)
    ids = tuple(ids[i] for i in order)
    if n:
        phi = field.features(0.0, x[order])
        with np.errstate(over="ignore", invalid="ignore"):
            matrix = np.sqrt(weight[order])[:, None] * np.column_stack(
                (phi, y[order] - phi @ field.readout))
        if not np.isfinite(matrix).all():
            raise ValueError("weighted augmented matrix is not finite")
        factor = np.linalg.qr(matrix, mode="r")
    else:
        factor = np.empty((0, k + outputs))
    if not np.isfinite(factor).all():
        raise ValueError("QR left the finite profile")
    factor.setflags(write=False)
    shard = ReadoutShard(parent, ids, total, factor)
    if len(shard.to_payload()) > MAX_PAYLOAD_BYTES:
        raise ValueError("shard payload exceeds the byte budget")
    return shard


def merge_readout_shards(field, shards, ridge, expected_sample_ids, protected_inputs=None):
    """Merge one covered row set and solve its global-mean ridge objective."""
    parent = _parent(field)
    if isinstance(ridge, (bool, np.bool_)) or not isinstance(ridge, numbers.Real):
        raise ValueError("ridge must be a positive finite real number")
    ridge = float(ridge)
    if not math.isfinite(ridge) or ridge <= 0:
        raise ValueError("ridge must be positive and finite")
    expected = _ids(expected_sample_ids)
    if not expected or not 0 < len(shards) <= MAX_SHARDS:
        raise ValueError("a nonempty covered row set and bounded shard list are required")
    k, outputs = field.readout.shape
    columns, seen, checked, payload = k + outputs, set(), [], 0
    for shard in shards:
        if not isinstance(shard, ReadoutShard) or shard.schema != SCHEMA:
            raise ValueError("unsupported QR shard")
        if shard.parent_sha256 != parent:
            raise ValueError("shard parent does not match the frozen field")
        ids = shard.sample_ids
        if (not isinstance(ids, tuple) or len(ids) > MAX_ROWS or
                not all(isinstance(i, str) for i in ids) or
                ids != tuple(sorted(ids)) or len(set(ids)) != len(ids)):
            raise ValueError("shard IDs are not unique canonical ordered IDs")
        if seen.intersection(ids):
            raise ValueError("duplicate sample IDs across shards")
        seen.update(ids)
        if len(seen) > MAX_ROWS:
            raise ValueError("combined sample count exceeds the profile")
        if (isinstance(shard.total_weight, (bool, np.bool_)) or
                not isinstance(shard.total_weight, numbers.Real) or
                not math.isfinite(shard.total_weight) or shard.total_weight < 0):
            raise ValueError("invalid shard weight")
        if not isinstance(shard.qr, np.ndarray):
            raise ValueError("shard QR must be a numeric array")
        factor = _array(shard.qr, "shard QR", 2)
        _work(len(ids), columns)
        if factor.shape != (min(len(ids), columns), columns):
            raise ValueError("shard QR dimensions or retained row count disagree")
        payload += len(shard.to_payload())
        if payload > MAX_PAYLOAD_BYTES:
            raise ValueError("combined shard payload exceeds the byte budget")
        checked.append((shard, factor))
    if seen != set(expected):
        raise ValueError("sample coverage differs from expected_sample_ids")
    total = _weight_sum(s.total_weight for s, _ in checked)
    if not math.isfinite(total) or total <= 0:
        raise ValueError("global weight must be positive and finite")
    factor, merge_qr, dense_work = None, 0, 0
    for shard, incoming in sorted(checked, key=lambda item: item[0].sample_ids):
        if not len(incoming):
            continue
        if factor is None:
            factor = incoming
        else:
            dense_work += _work(len(factor) + len(incoming), columns)
            if dense_work > MAX_DENSE_WORK:
                raise ValueError("sequential merge exceeds the dense work budget")
            factor = np.linalg.qr(np.vstack((factor, incoming)), mode="r")
            merge_qr += 1
    if factor is None or not np.isfinite(factor).all():
        raise ValueError("merged QR is empty or nonfinite")
    nullspace, protected_phi = np.eye(k), None
    rank, tolerance, protection_svd = 0, 0.0, 0
    if protected_inputs is not None:
        anchors = _array(protected_inputs, "protected inputs", 2)
        protected_phi = field.features(0.0, anchors)
        dense_work += _work(len(protected_phi), k)
        if dense_work > MAX_DENSE_WORK:
            raise ValueError("protection exceeds the dense work budget")
        _, singular, vt = np.linalg.svd(protected_phi, full_matrices=len(protected_phi) < k)
        tolerance = float(max(protected_phi.shape) * np.finfo(float).eps * singular[0])
        rank = int(np.sum(singular > tolerance))
        nullspace, protection_svd = vt[rank:].T, 1
    design = (factor[:, :k] @ nullspace) / math.sqrt(total)
    target = factor[:, k:] / math.sqrt(total)
    free, readout_svd = nullspace.shape[1], 0
    if free:
        dense_work += _work(len(design), free)
        if dense_work > MAX_DENSE_WORK:
            raise ValueError("ridge SVD exceeds the dense work budget")
        u, singular, vt = np.linalg.svd(design, full_matrices=False)
        coefficients = vt.T @ ((singular / (singular**2 + ridge))[:, None] * (u.T @ target))
        readout_svd = 1
    else:
        coefficients = np.zeros((0, outputs))
    delta = nullspace @ coefficients
    candidate = field.with_readout(field.readout + delta)
    error = design @ coefficients - target
    stationarity = design.T @ error + ridge * coefficients
    protected_error = 0.0 if protected_phi is None else float(np.max(np.abs(protected_phi @ delta)))
    data_loss = float(np.sum(error**2) / 2)
    report = {
        "solver": "global-mean-augmented-qr-protected-ridge-svd-v1",
        "parent_sha256": parent, "training_rows": len(seen), "total_weight": total,
        "sample_ids_sha256": hashlib.sha256(json.dumps(sorted(seen)).encode()).hexdigest(),
        "basis_count": k, "outputs": outputs, "ridge": ridge,
        "worker_count": len(checked), "worker_qr_count": sum(bool(s.sample_ids) for s, _ in checked),
        "merge_qr_count": merge_qr, "readout_svd_count": readout_svd,
        "protection_svd_count": protection_svd, "dense_work_units": dense_work,
        "worker_dense_work_units": sum(len(s.sample_ids) * columns * min(len(s.sample_ids), columns) for s, _ in checked),
        "work_unit_profile": "rows*cols*min(rows,cols); coordinator and worker QR/SVD proxies, not FLOPs",
        "max_dense_work_units": MAX_DENSE_WORK, "max_matrix_elements": MAX_ELEMENTS,
        "max_augmented_columns": MAX_COLUMNS, "payload_bytes": payload,
        "payload_encoding": "canonical-json-newline-little-endian-binary64-r-v1",
        "reduction_order": "canonical-id-tuples-sequential-left-fold",
        "protected_rank": rank, "protection_rank_tolerance": tolerance,
        "free_basis_dimension": free,
        "protection_basis_sha256": hashlib.sha256(nullspace.astype("<f8").tobytes()).hexdigest(),
        "reduced_stationarity_l2": float(np.linalg.norm(stationarity)),
        "protected_semantic_max_abs_change": protected_error,
        "parent_weighted_data_half_mse": float(np.sum(target**2) / 2),
        "weighted_data_half_mse": data_loss, "readout_change_l2": float(np.linalg.norm(delta)),
        "regularized_objective": data_loss + float(ridge * np.sum(delta**2) / 2),
        "normalization_mass_abs_residual": abs(float(np.sum((factor[:, :k] @ np.ones(k))**2)) - total),
        "coverage_verified": True, "raw_data_authenticity_verified": False,
        "neural_backward_calls": 0, "gradient_optimizer_steps": 0,
        "model_quality_evaluated": False,
    }
    if not all(math.isfinite(v) for v in report.values() if isinstance(v, float)):
        raise ValueError("merge diagnostics left the finite profile")
    return candidate, report
