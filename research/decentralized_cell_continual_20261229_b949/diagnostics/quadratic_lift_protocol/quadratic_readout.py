"""Bounded quadratic readout; no encoder, selection, or adoption in this module."""
from dataclasses import dataclass
import numpy as np

REGULARIZER, MAX_ROWS, MAX_BLOCK = 1e-6, 51200, 512


def finite(value):
    array = np.asarray(value, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("finite numeric array required")
    return array


def normalization(count, total, square, minimum, maximum):
    mean = total / count
    with np.errstate(over="raise", invalid="raise"):
        covariance = finite(square / count - np.outer(mean, mean))
        covariance = (covariance + covariance.T) / 2
    constant = minimum == maximum
    covariance[constant, :] = 0
    covariance[:, constant] = 0
    second = np.diag(square) / count
    if np.any(np.diag(covariance) < -1e-10 * np.maximum(1, second)):
        raise FloatingPointError("negative variance exceeds fixed allowance")
    scale = np.sqrt(np.maximum(np.diag(covariance), 1e-12))
    return mean, scale, covariance, constant


@dataclass(frozen=True)
class QuadraticReadout:
    mean_h: np.ndarray
    scale_h: np.ndarray
    mean_q: np.ndarray
    scale_q: np.ndarray
    label_mean: np.ndarray
    weight: np.ndarray
    gram: np.ndarray
    cross: np.ndarray
    diagnostics: dict

    def features(self, hidden):
        h = finite(hidden)
        width = self.mean_h.size
        if h.ndim != 2 or h.shape[1] != width or not 0 < h.shape[0] <= MAX_BLOCK:
            raise ValueError("aligned nonempty block of at most 512 rows required")
        z = (h - self.mean_h) / self.scale_h
        i, j = np.triu_indices(width)
        with np.errstate(over="raise", invalid="raise"):
            q = z[:, i] * z[:, j]
            phi = np.concatenate((z, (q - self.mean_q) / self.scale_q), axis=1)
        return finite(phi)

    def scores(self, hidden):
        return finite(self.features(hidden) @ self.weight + self.label_mean)

    def save(self, path):
        np.savez_compressed(path, mean_h=self.mean_h, scale_h=self.scale_h,
                            mean_q=self.mean_q, scale_q=self.scale_q,
                            label_mean=self.label_mean, weight=self.weight,
                            gram=self.gram, cross=self.cross,
                            regularizer=np.array(REGULARIZER))


class QuadraticStatistics:
    """Add missing third/fourth and label moments from actual frozen rows.

    The full diagnostic must first pass its separate four-seed identity gate.
    This kernel does not establish source, checkpoint, or hidden provenance.
    """

    def __init__(self, original):
        required = {"count", "x", "xx", "xy", "counts", "minimum", "maximum"}
        if set(original) != required:
            raise ValueError("complete original moment schema required")
        count = np.asarray(original["count"])
        if count.shape != () or count.dtype.kind not in "iu":
            raise ValueError("integer scalar count required")
        if any(np.asarray(v).dtype != np.dtype("float64") for k, v in original.items() if k != "count"):
            raise ValueError("original numeric moments must retain float64 dtype")
        self.expected = int(count)
        self.old = {k: finite(v).copy() for k, v in original.items() if k != "count"}
        self.width, self.classes = self.old["x"].size, self.old["counts"].size
        if not 0 < self.expected <= MAX_ROWS or not 1 <= self.width <= 32 or not 2 <= self.classes <= 256:
            raise ValueError("declared diagnostic dimensions exceed limits")
        shapes = {"x": (self.width,), "xx": (self.width, self.width),
                  "xy": (self.width, self.classes), "counts": (self.classes,),
                  "minimum": (self.width,), "maximum": (self.width,)}
        if any(self.old[k].shape != shape for k, shape in shapes.items()):
            raise ValueError("original statistic shape mismatch")
        if np.any(self.old["minimum"] > self.old["maximum"]) or np.any(self.old["counts"] < 0):
            raise ValueError("invalid original extrema or label counts")
        if self.old["counts"].sum() != self.expected:
            raise ValueError("original label counts do not cover declared rows")
        self.mean_h, self.scale_h, self.cov_h, self.constant_h = normalization(
            self.expected, self.old["x"], self.old["xx"], self.old["minimum"], self.old["maximum"])
        self.i, self.j = np.triu_indices(self.width)
        q = len(self.i)
        self.count = 0
        self.total_q, self.qq = np.zeros(q), np.zeros((q, q))
        self.hq, self.qy = np.zeros((self.width, q)), np.zeros((q, self.classes))
        self.minimum_q, self.maximum_q = np.full(q, np.inf), np.full(q, -np.inf)
        self.replayed = {k: np.zeros_like(v) for k, v in self.old.items()}
        self.replayed["minimum"].fill(np.inf)
        self.replayed["maximum"].fill(-np.inf)
        self.fit_attempted = False

    def add(self, hidden, targets):
        h, y = finite(hidden), np.asarray(targets)
        if y.ndim != 1 or y.dtype.kind not in "iu" or not 0 < y.size <= MAX_BLOCK:
            raise ValueError("bounded nonempty integer label block required")
        if h.shape != (y.size, self.width) or y.min() < 0 or y.max() >= self.classes:
            raise ValueError("hidden/label alignment or vocabulary mismatch")
        if self.fit_attempted or self.count + y.size > self.expected:
            raise ValueError("sealed statistics or excess exposure")
        with np.errstate(over="raise", invalid="raise"):
            z = (h - self.mean_h) / self.scale_h
            q = finite(z[:, self.i] * z[:, self.j])
            next_qq = finite(self.qq + q.T @ q)
            next_hq = finite(self.hq + h.T @ q)
            next_total_q = finite(self.total_q + q.sum(axis=0))
            replay = {k: v.copy() for k, v in self.replayed.items()}
            replay["x"] += h.sum(axis=0)
            replay["xx"] += h.T @ h
            np.add.at(replay["xy"].T, y, h)
            np.add.at(replay["counts"], y, 1)
            next_qy = self.qy.copy()
            np.add.at(next_qy.T, y, q)
            for value in [*replay.values(), next_qy]:
                # Initial extrema are updated before their finite check below.
                if value is not replay["minimum"] and value is not replay["maximum"]:
                    finite(value)
        replay["minimum"] = np.minimum(replay["minimum"], h.min(axis=0))
        replay["maximum"] = np.maximum(replay["maximum"], h.max(axis=0))
        self.qq, self.hq, self.total_q = next_qq, next_hq, next_total_q
        self.qy, self.replayed = next_qy, replay
        self.minimum_q = np.minimum(self.minimum_q, q.min(axis=0))
        self.maximum_q = np.maximum(self.maximum_q, q.max(axis=0))
        self.count += y.size

    def fit(self, original_affine_weight):
        if self.fit_attempted:
            raise ValueError("one fixed solve attempt per statistics object")
        self.fit_attempted = True
        if self.count != self.expected:
            raise ValueError("original training exposure not fully replayed")
        if any(self.old[k].tobytes() != self.replayed[k].tobytes() for k in self.old):
            raise ValueError("raw original moment replay is not byte exact")
        affine_weight = finite(original_affine_weight)
        if affine_weight.shape != (self.width, self.classes):
            raise ValueError("original affine weight shape mismatch")
        mean_q, scale_q, cov_q, constant_q = normalization(
            self.count, self.total_q, self.qq, self.minimum_q, self.maximum_q)
        label_mean = self.old["counts"] / self.count
        hq = self.hq / self.count - np.outer(self.mean_h, mean_q)
        hq[self.constant_h, :] = 0
        hq[:, constant_q] = 0
        hq /= np.outer(self.scale_h, scale_q)
        gram = np.block([[self.cov_h / np.outer(self.scale_h, self.scale_h), hq],
                         [hq.T, cov_q / np.outer(scale_q, scale_q)]])
        cross_h = (self.old["xy"] / self.count - np.outer(self.mean_h, label_mean)) / self.scale_h[:, None]
        cross_q = (self.qy / self.count - np.outer(mean_q, label_mean)) / scale_q[:, None]
        cross_h[self.constant_h] = 0
        cross_q[constant_q] = 0
        cross = finite(np.concatenate((cross_h, cross_q), axis=0))
        matrix = finite((gram + gram.T) / 2 + REGULARIZER * np.eye(gram.shape[0]))
        eigenvalues = np.linalg.eigvalsh(matrix)
        if not np.isfinite(eigenvalues).all() or eigenvalues[0] <= 0:
            raise FloatingPointError("regularized matrix is not positive definite")
        weight = finite(np.linalg.solve(matrix, cross))
        residual = float(np.linalg.norm(matrix @ weight - cross) / max(np.linalg.norm(cross), 1e-300))
        if residual > 1e-8:
            raise FloatingPointError("normal residual exceeds fixed tolerance")
        raw = float(1 - label_mean @ label_mean + np.sum(weight * (gram @ weight)) - 2 * np.sum(weight * cross))
        objective = raw + REGULARIZER * float(np.sum(weight * weight))
        old_raw = float(1 - label_mean @ label_mean + np.sum(affine_weight * (gram[:self.width, :self.width] @ affine_weight)) - 2 * np.sum(affine_weight * cross_h))
        old_objective = old_raw + REGULARIZER * float(np.sum(affine_weight * affine_weight))
        if not np.isfinite([raw, objective, old_objective]).all() or objective > old_objective + 1e-8:
            raise FloatingPointError("nested penalized objective check failed")
        diagnostics = dict(target_count=self.count, regularizer=REGULARIZER,
                           raw_training_loss_from_moments=raw, penalized_training_objective=objective,
                           original_affine_penalized_objective=old_objective,
                           relative_normal_residual=residual,
                           minimum_regularized_eigenvalue=float(eigenvalues[0]),
                           condition_estimate=float(eigenvalues[-1] / eigenvalues[0]),
                           quadratic_features=len(self.i), maximum_block_rows=MAX_BLOCK,
                           raw_original_moments_replayed_exactly=True,
                           empirical_generalization_claimed=False)
        return QuadraticReadout(self.mean_h, self.scale_h, mean_q, scale_q,
                                label_mean, weight, gram, cross, diagnostics)
