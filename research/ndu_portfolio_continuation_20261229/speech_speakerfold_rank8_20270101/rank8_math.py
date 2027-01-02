"""Train-only rank-eight PCA and masked logit ridge; no model or file access."""
from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np

RANK = 8
RIDGES = (1e-6, 1e-3, 1.0, 1e3)
ATOL, RTOL = 2e-12, 2e-10
PCA_RESIDUAL_LIMIT = 1e-10
PCA_ORTHOGONAL_LIMIT = 1e-10
PCA_RELATIVE_GAP_MINIMUM = 1e-8
PCA_NONZERO_MINIMUM = 1e-12
PROJECTION_SCALE_FLOOR = 1e-6
RIDGE_RESIDUAL_LIMIT = 1e-10


def finite_array(value, shape=None):
    value = np.asarray(value, dtype=np.float64)
    if shape is not None and value.shape != shape:
        raise ValueError("fixed array shape")
    if not np.isfinite(value).all():
        raise ValueError("finite FP64 array required")
    return value


def digest(value):
    a = np.ascontiguousarray(value)
    header = json.dumps(dict(shape=list(a.shape), dtype=a.dtype.str),
                        sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(header + b"\n" + a.tobytes()).hexdigest()


def immutable(value):
    result = np.array(value, dtype=np.float64, order="C", copy=True)
    if not np.isfinite(result).all():
        raise ValueError("finite immutable array")
    result.flags.writeable = False
    return result


def rows_checked(rows, count):
    rows = tuple(rows)
    if (len(rows) != count or count not in (48, 64)
            or any(type(i) is not int or not 0 <= i < 64 for i in rows)
            or tuple(sorted(set(rows))) != rows):
        raise ValueError("canonical unique original training-row indices")
    return rows


def begin(work, kind, detail):
    return None if work is None else work.begin(kind, detail)


def end(work, token, detail):
    if work is not None:
        work.end(token, detail)


@dataclass(frozen=True)
class Subspace:
    mean: np.ndarray
    projection: np.ndarray
    scale: np.ndarray
    design: np.ndarray
    row_ids: tuple
    identities: tuple
    record: dict

    def check(self):
        arrays = (self.mean, self.projection, self.scale, self.design)
        if tuple(digest(a) for a in arrays) != self.identities:
            raise ValueError("fitted training subspace changed")
        if any(a.flags.writeable for a in arrays):
            raise ValueError("fitted subspace must remain read-only")


@dataclass(frozen=True)
class Head:
    subspace: Subspace
    coefficients: np.ndarray
    weight: np.ndarray
    bias: np.ndarray
    identities: tuple
    record: dict

    def check(self):
        self.subspace.check()
        arrays = (self.coefficients, self.weight, self.bias)
        if tuple(digest(a) for a in arrays) != self.identities:
            raise ValueError("fitted readout changed")
        if any(a.flags.writeable for a in arrays):
            raise ValueError("fitted readout must remain read-only")


def fit_subspace(hidden, row_ids, work=None):
    """Only the supplied 48 or 64 training rows can affect preprocessing."""
    hidden = finite_array(hidden)
    n = len(hidden)
    row_ids = rows_checked(row_ids, n)
    if hidden.shape != (n, 64) or np.any(np.abs(hidden) > 1):
        raise ValueError("one 64-dimensional hidden row per training example")
    token = begin(work, "pca", dict(rows=n, columns=64, rank=RANK))
    mean = hidden.mean(axis=0)
    centered = hidden - mean
    u, singular, vt = np.linalg.svd(centered, full_matrices=False)
    if (not np.isfinite(singular).all() or len(singular) < RANK + 1
            or np.any(singular < 0) or np.any(singular[:-1] < singular[1:])):
        raise ArithmeticError("finite ordered PCA singular values required")
    reconstruction = (u * singular) @ vt
    residual = float(np.linalg.norm(reconstruction - centered, ord=np.inf)
                     / max(float(np.linalg.norm(centered, ord=np.inf)), 1e-300))
    projection = vt[:RANK].T.copy()
    for j in range(RANK):
        pivot = int(np.argmax(np.abs(projection[:, j])))
        if projection[pivot, j] < 0:
            projection[:, j] *= -1
    orthogonal_error = float(np.max(np.abs(projection.T @ projection
                                           - np.eye(RANK))))
    score = centered @ projection
    raw_scale = score.std(axis=0)
    scale = np.maximum(raw_scale, PROJECTION_SCALE_FLOOR)
    design = np.column_stack((score / scale, np.ones(n)))
    gap = float(singular[RANK-1] - singular[RANK])
    scale_for_gap = max(float(singular[0]), 1e-300)
    record = dict(
        train_rows=list(row_ids), fit_row_count=n, rank=RANK,
        centered_singular_values=singular.tolist(),
        svd_scaled_reconstruction_residual=residual,
        projection_orthogonal_max_error=orthogonal_error,
        boundary_singular_gap=gap,
        relative_boundary_singular_gap=gap / scale_for_gap,
        projected_standard_deviation=raw_scale.tolist(),
        projection_scale_floor=PROJECTION_SCALE_FLOOR,
        scale_floor_count=int(np.sum(raw_scale < PROJECTION_SCALE_FLOOR)),
        target_used_for_preprocessing=False,
        mean_sha256=digest(mean), projection_sha256=digest(projection),
        scale_sha256=digest(scale), design_sha256=digest(design))
    end(work, token, dict(svd_residual=residual,
                         projection_orthogonal_error=orthogonal_error))
    if (not math.isfinite(residual) or not math.isfinite(orthogonal_error)
            or residual > PCA_RESIDUAL_LIMIT
            or orthogonal_error > PCA_ORTHOGONAL_LIMIT
            or singular[RANK-1] <= PCA_NONZERO_MINIMUM * max(1.0, float(singular[0]))
            or gap <= PCA_RELATIVE_GAP_MINIMUM * scale_for_gap):
        raise ArithmeticError("fixed rank-eight PCA numerical/gap gate")
    arrays = tuple(immutable(a) for a in (mean, projection, scale, design))
    result = Subspace(*arrays, row_ids=row_ids,
                      identities=tuple(digest(a) for a in arrays), record=record)
    result.check()
    return result


def target_checked(target, lengths, rows):
    target = finite_array(target, (rows, 4096))
    lengths = np.asarray(lengths)
    if (lengths.shape != (rows,) or lengths.dtype.kind not in "iu"
            or np.any(lengths <= 0) or np.any(lengths > 4096)
            or np.any(np.abs(target) > 1)):
        raise ValueError("fixed PCM support and positive valid lengths")
    mask = np.arange(4096)[None, :] < lengths[:, None]
    if np.any(target[~mask] != 0):
        raise ValueError("unchanged zero PCM padding")
    return target, lengths, mask


def fit_head(subspace, target, lengths, ridge, work=None):
    """Fit the same atanh surrogate/length weighting in nine coordinates."""
    subspace.check()
    if type(ridge) not in (float, int) or ridge not in RIDGES:
        raise ValueError("one of the four predeclared positive ridge values")
    n = len(subspace.row_ids)
    target, lengths, mask = target_checked(target, lengths, n)
    x = subspace.design
    clipped = np.clip(target, -1 + 2**-15, 1 - 2**-15)
    transformed = np.arctanh(clipped)
    patterns, inverse = np.unique(mask.T, axis=0, return_inverse=True)
    if len(patterns) > n + 1:
        raise ValueError("prefix-mask group bound")
    row_weight = 4096 / lengths / n
    coefficients = np.zeros((RANK + 1, 4096), dtype=np.float64)
    records = []
    for group_index, active in enumerate(patterns):
        columns = np.flatnonzero(inverse == group_index)
        token = begin(work, "ridge", dict(
            rows=n, dimension=RANK+1, columns=len(columns),
            ridge=float(ridge), group=group_index))
        w = row_weight * active
        gram = x.T @ (w[:, None] * x) + ridge * np.eye(RANK+1)
        rhs = x.T @ (w[:, None] * transformed[:, columns])
        solution = np.linalg.solve(gram, rhs)
        finite_array(solution)
        denominator = (np.linalg.norm(gram, ord=np.inf)
                       * np.linalg.norm(solution, ord=np.inf)
                       + np.linalg.norm(rhs, ord=np.inf) + 1e-300)
        residual = float(np.linalg.norm(gram @ solution - rhs, ord=np.inf)
                         / denominator)
        end(work, token, dict(scaled_normal_residual=residual))
        if not math.isfinite(residual) or residual > RIDGE_RESIDUAL_LIMIT:
            raise ArithmeticError("fixed ridge normal-equation residual gate")
        coefficients[:, columns] = solution
        records.append(dict(group=group_index, columns=len(columns),
                            active_rows=int(np.sum(active)),
                            scaled_normal_residual=residual))
    token = begin(work, "fold", dict(rank=RANK, hidden=64, outputs=4096))
    flattened = (subspace.projection / subspace.scale[None, :]) @ coefficients[:-1]
    weight = flattened.T
    bias = coefficients[-1] - subspace.mean @ flattened
    finite_array(weight); finite_array(bias)
    end(work, token, {})
    subspace.check()
    arrays = tuple(immutable(a) for a in (coefficients, weight, bias))
    record = dict(
        ridge=float(ridge), train_rows=list(subspace.row_ids),
        dimension=RANK+1, mask_groups=len(records), groups=records,
        maximum_scaled_normal_residual=max(
            r["scaled_normal_residual"] for r in records),
        clipped_valid_target_samples=int(np.sum(mask & (target != clipped))),
        penalty_includes_intercept=True, transformed_target_surrogate=True,
        weight_sha256=digest(weight), bias_sha256=digest(bias),
        coefficient_sha256=digest(coefficients),
        subspace_mean_sha256=subspace.record["mean_sha256"],
        subspace_projection_sha256=subspace.record["projection_sha256"],
        subspace_scale_sha256=subspace.record["scale_sha256"])
    result = Head(subspace, *arrays,
                  identities=tuple(digest(a) for a in arrays), record=record)
    result.check()
    return result


def predict_and_check(hidden, head, work=None):
    """Charge and compare both the reduced head and folded original-shaped head."""
    head.check()
    hidden = finite_array(hidden)
    if (hidden.ndim != 2 or hidden.shape[1] != 64 or len(hidden) not in (16, 64)
            or np.any(np.abs(hidden) > 1)):
        raise ValueError("fixed held-fold or complete split hidden rows")
    token = begin(work, "head", dict(rows=len(hidden), rank=RANK,
                                     hidden=64, outputs=4096))
    state = head.subspace
    z = ((hidden - state.mean) @ state.projection) / state.scale
    reduced_logit = z @ head.coefficients[:-1] + head.coefficients[-1]
    folded_logit = hidden @ head.weight.T + head.bias
    reduced = np.tanh(finite_array(reduced_logit))
    folded = np.tanh(finite_array(folded_logit))
    logit_error = float(np.max(np.abs(reduced_logit - folded_logit)))
    output_error = float(np.max(np.abs(reduced - folded)))
    end(work, token, dict(max_logit_error=logit_error, max_output_error=output_error))
    if (not np.allclose(reduced_logit, folded_logit, atol=ATOL, rtol=RTOL)
            or not np.allclose(reduced, folded, atol=ATOL, rtol=RTOL)):
        raise ArithmeticError("reduced-to-folded head consistency gate")
    head.check()
    return folded, dict(max_logit_error=logit_error, max_output_error=output_error)


def speaker_folds(manifest):
    """Bind actual speaker metadata to the already frozen original row ordering."""
    if manifest.get("samples_per_modality_per_split") != 64:
        raise ValueError("fixed development sample count")
    speech = manifest["speech"]
    if speech.get("selected_speakers_disjoint") is not True:
        raise ValueError("original cross-split speaker declaration")
    records = speech["split_records"]["train"]["selected_records"]
    expected = [block*64 + offset for block in range(4) for offset in range(16)]
    if (len(records) != 64
            or [r["source_row"] for r in records] != expected):
        raise ValueError("original source row sequence")
    speakers = []
    for record in records:
        speaker = record["speaker"]
        if not isinstance(speaker, str) or not speaker or len(speaker) > 128:
            raise ValueError("bounded actual speaker identifier")
        if speaker not in speakers:
            speakers.append(speaker)
    if len(speakers) != 4:
        raise ValueError("four actual distinct original training speakers")
    folds = []
    all_indices = set(range(64))
    for index, speaker in enumerate(speakers):
        held = tuple(i for i, r in enumerate(records) if r["speaker"] == speaker)
        training = tuple(sorted(all_indices - set(held)))
        if held != tuple(range(index*16, (index+1)*16)) or len(training) != 48:
            raise ValueError("actual speaker membership differs from fixed row groups")
        if set(training) & set(held) or set(training) | set(held) != all_indices:
            raise ValueError("disjoint complete training-only fold")
        folds.append((training, held))
    for split in ("validation", "test"):
        other = speech["split_records"][split]["selected_records"]
        if len(other) != 64:
            raise ValueError("original complete development split metadata")
        if set(speakers) & {r["speaker"] for r in other}:
            raise ValueError("actual cross-split speaker overlap")
    return tuple(folds)


def choose_lambda(rows):
    if (len(rows) != len(RIDGES)
            or tuple(r["ridge"] for r in rows) != RIDGES):
        raise ValueError("exact predeclared ridge order")
    values = [r["summary"]["common_ndu"]["value"] for r in rows]
    if any(not math.isfinite(v) for v in values):
        raise ArithmeticError("finite training OOF values")
    # No validation/test value can enter this interface.
    return min(rows, key=lambda r: (-r["summary"]["common_ndu"]["value"],
                                    r["ridge"]))["ridge"]
