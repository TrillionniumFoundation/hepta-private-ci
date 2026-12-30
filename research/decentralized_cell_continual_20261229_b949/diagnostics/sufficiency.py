"""Empirical representation diagnostics; no population or projected-head guarantee."""
from collections import Counter, defaultdict
from fractions import Fraction
from numbers import Integral

import numpy as np


def rational(value):
    value = Fraction(value)
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "value": float(value)}


def checked_labels(labels, classes):
    if not isinstance(classes, Integral) or isinstance(classes, (bool, np.bool_)) or classes < 2:
        raise ValueError("classes must be an integer >= 2")
    labels = list(labels)
    if not labels or any(not isinstance(v, Integral) or isinstance(v, (bool, np.bool_))
                         or not 0 <= v < classes for v in labels):
        raise ValueError("labels must be nonempty integer class indices")
    return [int(v) for v in labels]


def collision_floor(keys, labels, classes):
    """Exact empirical Brier bound only for predictors observing this complete key."""
    labels, keys = checked_labels(labels, classes), list(keys)
    if len(keys) != len(labels):
        raise ValueError("keys and labels must align")
    groups = defaultdict(Counter)
    for key, label in zip(keys, labels):
        groups[key][label] += 1
    error, correct, singletons, conflicts, conflict_records = Fraction(0), 0, 0, 0, 0
    for counts in groups.values():
        n = sum(counts.values())
        error += n - Fraction(sum(c * c for c in counts.values()), n)
        correct += max(counts.values())
        singletons += n == 1
        conflicts += len(counts) > 1
        conflict_records += n if len(counts) > 1 else 0
    n = len(labels)
    return {"observations": n, "distinct_keys": len(groups), "singleton_keys": singletons,
            "singleton_record_fraction": singletons / n, "conflicting_keys": conflicts,
            "records_in_conflicting_keys": conflict_records,
            "empirical_brier_floor": rational(error / n),
            "empirical_accuracy_ceiling": rational(Fraction(correct, n)),
            "scope": "empirical distribution; any predictor using only this complete key",
            "population_lower_bound": False}


def refinement_gain(coarse, refined, labels, classes):
    coarse, refined, labels = list(coarse), list(refined), checked_labels(labels, classes)
    if not len(coarse) == len(refined) == len(labels):
        raise ValueError("refinement rows must align")
    parents = {}
    for parent, child in zip(coarse, refined):
        if child in parents and parents[child] != parent:
            raise ValueError("refined key does not determine coarse key")
        parents[child] = parent
    before = collision_floor(coarse, labels, classes)["empirical_brier_floor"]
    after = collision_floor(refined, labels, classes)["empirical_brier_floor"]
    gain = Fraction(int(before["numerator"]), int(before["denominator"])) - Fraction(
        int(after["numerator"]), int(after["denominator"]))
    if gain < 0:
        raise ArithmeticError("negative exact refinement gain")
    return {"empirical_oracle_gain": rational(gain), "generalization_gain_claimed": False}


def checked_q24(features):
    rows = [tuple(row) for row in features]
    if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("features must be a nonempty rectangular matrix")
    if any(not isinstance(v, Integral) or isinstance(v, (bool, np.bool_))
           or not -(1 << 63) <= int(v) < (1 << 63) for row in rows for v in row):
        raise ValueError("Q24 values must be signed 64-bit integers, without rounding")
    return [tuple(int(v) for v in row) for row in rows]


def exact_linear_floor(features_q24, labels, classes, *, bias=True):
    rows, labels = checked_q24(features_q24), checked_labels(labels, classes)
    if len(rows) != len(labels) or len(rows) > 4096 or len(rows[0]) > 12:
        raise ValueError("exact diagnostic requires aligned rows, n <= 4096 and d <= 12")
    x = [list(row) + ([1] if bias else []) for row in rows]
    n, d, observed = len(x), len(x[0]), sorted(set(labels))
    cross = [[sum(row[j] for row, label in zip(x, labels) if label == k)
              for k in observed] for j in range(d)]
    gram = [[sum(row[j] * row[k] for row in x) for k in range(d)] for j in range(d)]
    augmented = [list(map(Fraction, g + c)) for g, c in zip(gram, cross)]
    pivots = []
    for col in range(d):
        r = len(pivots)
        pivot = next((i for i in range(r, d) if augmented[i][col]), None)
        if pivot is None:
            continue
        augmented[r], augmented[pivot] = augmented[pivot], augmented[r]
        divisor = augmented[r][col]
        augmented[r] = [v / divisor for v in augmented[r]]
        for i in range(d):
            if i != r and augmented[i][col]:
                multiple = augmented[i][col]
                augmented[i] = [a - multiple * b for a, b in zip(augmented[i], augmented[r])]
        pivots.append(col)
    if any(any(row[d:]) for row in augmented[len(pivots):]):
        raise ArithmeticError("inconsistent Gram system")
    energy = sum(Fraction(cross[col][k]) * augmented[r][d + k]
                 for r, col in enumerate(pivots) for k in range(len(observed)))
    floor = 1 - energy / n
    if not 0 <= floor <= 1:
        raise ArithmeticError("invalid exact residual")
    return {"observations": n, "design_columns": d, "exact_rank": len(pivots),
            "bias_included": bias, "raw_linear_squared_error_floor": rational(floor),
            "scope": "raw affine scores on these rows; excludes nonlinear probability maps",
            "population_lower_bound": False}


def numeric_linear_residual(features, labels, classes, *, bias=True, rcond=None):
    original = np.asarray(features)
    if original.dtype.kind not in "fiu":
        raise ValueError("features must have a real numeric dtype")
    x, y = original.astype(np.float64), np.asarray(checked_labels(labels, classes))
    if x.ndim != 2 or x.shape[0] != y.size or not x.shape[1] or not np.isfinite(x).all():
        raise ValueError("features must be finite and aligned")
    if bias:
        x = np.column_stack((x, np.ones(len(x))))
    cutoff = np.finfo(float).eps * max(x.shape) if rcond is None else float(rcond)
    if not np.isfinite(cutoff) or not 0 <= cutoff < 1:
        raise ValueError("invalid relative singular cutoff")
    u, singular, _ = np.linalg.svd(x, full_matrices=False)
    keep = singular > cutoff * singular[0] if singular[0] else np.zeros_like(singular, dtype=bool)
    u = u[:, keep]
    cross = np.zeros((classes, u.shape[1]))
    np.add.at(cross, y, u)
    residual = 1 - np.sum(cross * cross) / len(x)
    if residual < -1e-10:
        raise ArithmeticError("invalid numerical residual")
    return {"observations": len(x), "design_columns": x.shape[1], "retained_rank": int(keep.sum()),
            "relative_singular_cutoff": cutoff, "singular_values": singular.tolist(),
            "retained_subspace_residual": float(max(0, residual)),
            "exact_linear_lower_bound_claimed": False, "population_lower_bound": False,
            "scope": "floating SVD retained subspace; not a rigorous rank or projected-head bound"}


def numeric_moment_residual(count, sums, gram, cross, label_counts, minimum, maximum):
    n = np.asarray(count).item()
    if not isinstance(n, Integral) or isinstance(n, bool) or n <= 0:
        raise ValueError("count must be a positive integer")
    arrays = [np.asarray(v) for v in (sums, gram, cross, label_counts, minimum, maximum)]
    if any(a.dtype.kind not in "fiu" for a in arrays):
        raise ValueError("moments must have real numeric dtypes")
    x, xx, xy, counts, low, high = [a.astype(np.float64) for a in arrays]
    if (x.ndim != 1 or not x.size or counts.ndim != 1 or counts.size < 2
            or xx.shape != (x.size, x.size) or xy.shape != (x.size, counts.size)
            or low.shape != x.shape or high.shape != x.shape
            or any(not np.isfinite(a).all() for a in (x, xx, xy, counts, low, high))
            or np.any(counts < 0) or np.any(counts != np.floor(counts))
            or counts.sum() != n or np.any(low > high)):
        raise ValueError("invalid moment shapes, values or counts")
    mean, label_mean = x / n, counts / n
    cov = xx / n - np.outer(mean, mean)
    cov = (cov + cov.T) / 2
    centered_cross = xy / n - np.outer(mean, label_mean)
    constant = low == high
    cov[constant, :], cov[:, constant], centered_cross[constant, :] = 0, 0, 0
    scale = np.sqrt(np.maximum(np.diag(cov), 1e-12))
    cov /= np.outer(scale, scale)
    centered_cross /= scale[:, None]
    values, vectors = np.linalg.eigh(cov)
    if values[0] < -1e-10 * max(1, np.max(np.abs(values))):
        raise ValueError("moments are not positive semidefinite within tolerance")
    cutoff = np.finfo(float).eps * x.size * max(0, values[-1])
    keep = values > cutoff
    coordinates = vectors[:, keep].T @ centered_cross
    energy = np.sum(coordinates * coordinates / values[keep, None])
    residual = 1 - label_mean @ label_mean - energy
    if residual < -1e-9:
        raise ValueError("inconsistent moment residual")
    return {"observations": int(n), "retained_centered_rank": int(keep.sum()),
            "standardized_gram_eigenvalues": values.tolist(), "eigen_cutoff": float(cutoff),
            "raw_affine_retained_subspace_residual": float(max(0, residual)),
            "cross_outside_retained_range_norm": float(np.linalg.norm(
                centered_cross - vectors[:, keep] @ coordinates)),
            "collision_floor_available": False, "exact_linear_lower_bound_claimed": False,
            "scope": "floating centered moments; raw affine scores, no nonlinear probability map"}


def disjoint_partition_ids(partitions):
    seen = set()
    if not set(partitions).issubset({"fit", "selection", "evaluation"}):
        raise ValueError("unsupported partition role")
    for ids in partitions.values():
        for identity in ids:
            if identity in seen:
                raise ValueError("reused observation or group identity")
            seen.add(identity)
    return {"unique_observations": len(seen), "independence_verified": False}
