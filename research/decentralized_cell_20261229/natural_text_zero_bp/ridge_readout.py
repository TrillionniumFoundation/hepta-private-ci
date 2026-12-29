"""Analytic frozen-feature readout and explicitly normalized byte probabilities."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import time
import numpy as np

DELTA = 1e-6
LAMBDAS = (1e-6, 1e-4, 1e-2, 1.0, 100.0)
CLASSES = 256

def checked_targets(targets, classes):
    y = np.asarray(targets)
    if y.ndim != 1 or y.dtype.kind not in "iu" or y.size == 0:
        raise ValueError("nonempty one-dimensional integer targets required")
    if y.min() < 0 or y.max() >= classes:
        raise ValueError("target outside declared vocabulary")
    return y.astype(np.int64, copy=False)

def simplex_projection(scores):
    values = np.asarray(scores, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] < 2 or not np.isfinite(values).all():
        raise ValueError("finite two-dimensional scores required")
    ordered = np.sort(values, axis=1)[:, ::-1]
    shifted_sums = np.cumsum(ordered, axis=1) - 1.0
    indices = np.arange(1, values.shape[1] + 1, dtype=np.float64)
    support = (ordered - shifted_sums / indices > 0).sum(axis=1)
    if np.any(support == 0):
        raise FloatingPointError("simplex support lost numerically")
    theta = shifted_sums[np.arange(values.shape[0]), support - 1] / support
    projected = np.maximum(values - theta[:, None], 0.0)
    sums = projected.sum(axis=1)
    if not np.isfinite(sums).all() or np.max(np.abs(sums - 1.0), initial=0) > 1e-10:
        raise FloatingPointError("simplex probability sum outside numeric tolerance")
    return projected / sums[:, None]

def mixed_probabilities(probabilities, delta=DELTA):
    p = np.asarray(probabilities, dtype=np.float64)
    if (p.ndim != 2 or p.shape[1] < 2 or not np.isfinite(p).all()
            or np.any(p < 0) or not 0 < delta < 1):
        raise ValueError("finite nonnegative probabilities and fixed mixing mass required")
    sums = p.sum(axis=1)
    if np.max(np.abs(sums - 1), initial=0) > 1e-10:
        raise ValueError("probabilities must already sum to one")
    return (1.0 - delta) * (p / sums[:, None]) + delta / p.shape[1]

@dataclass
class RidgeReadout:
    mean: np.ndarray
    scale: np.ndarray
    label_mean: np.ndarray
    weight: np.ndarray
    regularizer: float
    diagnostics: dict

    def scores(self, hidden):
        h = np.asarray(hidden, dtype=np.float64)
        if h.ndim != 2 or h.shape[1] != self.mean.size or not np.isfinite(h).all():
            raise ValueError("hidden width or finite-value mismatch")
        return ((h - self.mean) / self.scale) @ self.weight + self.label_mean

    def probabilities(self, hidden):
        return mixed_probabilities(simplex_projection(self.scores(hidden)))

    def save(self, path):
        np.savez_compressed(path, mean=self.mean, scale=self.scale, label_mean=self.label_mean,
                            weight=self.weight, regularizer=np.array(self.regularizer))

class RidgeStatistics:
    def __init__(self, width, classes=CLASSES):
        if width < 1 or classes < 2:
            raise ValueError("positive feature width and vocabulary required")
        self.width, self.classes, self.count = width, classes, 0
        self.x = np.zeros(width, dtype=np.float64)
        self.xx = np.zeros((width, width), dtype=np.float64)
        self.xy = np.zeros((width, classes), dtype=np.float64)
        self.counts = np.zeros(classes, dtype=np.float64)
        self.minimum = np.full(width, np.inf, dtype=np.float64)
        self.maximum = np.full(width, -np.inf, dtype=np.float64)

    def add(self, hidden, targets):
        h = np.asarray(hidden, dtype=np.float64)
        y = checked_targets(targets, self.classes)
        if h.shape != (y.size, self.width) or not np.isfinite(h).all():
            raise ValueError("aligned finite features and labels required")
        self.count += y.size
        self.x += h.sum(axis=0)
        self.xx += h.T @ h
        np.add.at(self.xy.T, y, h)
        np.add.at(self.counts, y, 1.0)
        self.minimum = np.minimum(self.minimum, h.min(axis=0))
        self.maximum = np.maximum(self.maximum, h.max(axis=0))

    def fit(self, regularizer):
        lam = float(regularizer)
        if self.count == 0 or not np.isfinite(lam) or lam <= 0:
            raise ValueError("nonempty statistics and positive finite regularizer required")
        mean, label_mean = self.x / self.count, self.counts / self.count
        covariance = self.xx / self.count - np.outer(mean, mean)
        covariance = (covariance + covariance.T) / 2.0
        constant = self.minimum == self.maximum
        covariance[constant, :] = 0.0
        covariance[:, constant] = 0.0
        second = np.diag(self.xx) / self.count
        if np.any(np.diag(covariance) < -1e-10 * np.maximum(1.0, second)):
            raise FloatingPointError("negative training variance exceeds roundoff allowance")
        scale = np.sqrt(np.maximum(np.diag(covariance), 1e-12))
        standardized = covariance / np.outer(scale, scale)
        cross = (self.xy / self.count - np.outer(mean, label_mean)) / scale[:, None]
        cross[constant, :] = 0.0
        matrix = standardized + lam * np.eye(self.width)
        weight = np.linalg.solve(matrix, cross)
        if not np.isfinite(weight).all():
            raise FloatingPointError("nonfinite ridge solution")
        residual = np.linalg.norm(matrix @ weight - cross) / max(np.linalg.norm(cross), 1e-300)
        surrogate = (1.0 - label_mean @ label_mean +
                     np.sum(weight * (standardized @ weight)) - 2 * np.sum(weight * cross))
        diagnostics = dict(training_targets=self.count, regularizer=lam,
                           regularizer_convention="mean squared sum-of-class error + lambda*||W||_F^2",
                           standardized_gram_condition=float(np.linalg.cond(matrix)),
                           relative_normal_equation_residual=float(residual),
                           training_raw_surrogate_brier=float(surrogate),
                           penalized_training_objective=float(surrogate + lam * np.sum(weight * weight)),
                           feature_scale_floor=1e-6, bias_regularized=False)
        diagnostics["exact_observed_constant_features"] = int(constant.sum())
        return RidgeReadout(mean, scale, label_mean, weight, lam, diagnostics)

    def save(self, path):
        np.savez_compressed(path, count=np.array(self.count), x=self.x, xx=self.xx,
                            xy=self.xy, counts=self.counts, minimum=self.minimum, maximum=self.maximum)

class Metrics:
    def __init__(self, retain=False):
        self.count = 0
        self.brier_sum = self.nll_sum = 0.0
        self.correct = 0
        self.maximum_probability_sum_error = 0.0
        self.digest = hashlib.sha256()
        self.retained = [] if retain else None
        self.classes = None

    def add(self, probabilities, targets):
        p = np.asarray(probabilities, dtype=np.float64)
        y = checked_targets(targets, p.shape[1] if p.ndim == 2 else 0)
        if p.ndim != 2 or p.shape[0] != y.size or not np.isfinite(p).all() or np.any(p <= 0):
            raise ValueError("aligned strictly positive finite probabilities required")
        error = float(np.max(np.abs(p.sum(axis=1) - 1.0), initial=0))
        if error > 1e-10:
            raise ValueError("probability sum invalid")
        if self.classes is not None and self.classes != p.shape[1]:
            raise ValueError("vocabulary changed within one metric stream")
        self.classes = p.shape[1]
        truth_p = p[np.arange(y.size), y]
        loss = np.einsum("ij,ij->i", p, p) - 2.0 * truth_p + 1.0
        if np.any(loss < -1e-12):
            raise FloatingPointError("negative Brier beyond rounding allowance")
        loss = np.maximum(loss, 0)
        nll = -np.log(truth_p)
        self.count += y.size
        self.brier_sum += float(loss.sum(dtype=np.float64))
        self.nll_sum += float(nll.sum(dtype=np.float64))
        prediction = np.argmax(p, axis=1)
        self.correct += int(np.sum(prediction == y))
        if self.retained is not None:
            self.retained.append((y.copy(), prediction.copy(), loss.copy(), nll.copy()))
        self.maximum_probability_sum_error = max(self.maximum_probability_sum_error, error)
        self.digest.update(np.ascontiguousarray(y, dtype="<i8").tobytes())
        self.digest.update(np.ascontiguousarray(loss, dtype="<f8").tobytes())
        self.digest.update(np.ascontiguousarray(nll, dtype="<f8").tobytes())

    def save(self, path):
        if not self.retained:
            raise ValueError("per-target retention was not enabled or is empty")
        start = time.perf_counter()
        target = np.concatenate([r[0] for r in self.retained]).astype(np.int64)
        predicted = np.concatenate([r[1] for r in self.retained]).astype(np.int64)
        brier = np.concatenate([r[2] for r in self.retained])
        nll = np.concatenate([r[3] for r in self.retained])
        np.savez_compressed(path, target=target, predicted=predicted, brier=brier, nll=nll,
                            correct=(target == predicted).astype(np.uint8),
                            chunk_lengths=np.array([len(r[0]) for r in self.retained], dtype=np.int64))
        written = Path(path)
        raw = written.read_bytes()
        return dict(file=written.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                    write_seconds=time.perf_counter() - start, target_count=int(target.size),
                    includes_full_probability_matrix=False)

    def result(self, expected_count):
        if self.count != expected_count or self.count == 0:
            raise ValueError("held-out target coverage mismatch")
        nll = self.nll_sum / self.count
        return dict(target_bytes=self.count, brier_per_target=self.brier_sum / self.count,
                    nll_nats_per_byte=nll, bits_per_byte=nll / np.log(2),
                    accuracy=self.correct / self.count,
                    maximum_probability_sum_error=self.maximum_probability_sum_error,
                    target_loss_digest_sha256=self.digest.hexdigest(),
                    brier_convention=f"sum over {self.classes} classes, then mean over targets",
                    vocabulary_size=self.classes,
                    probability_uniform_mix=DELTA)

def fit_window_bigram(xs, ys, smoothing=0.1):
    x = np.asarray(xs, dtype=np.int64).reshape(-1)
    y = checked_targets(np.asarray(ys).reshape(-1), CLASSES)
    if x.shape != y.shape or np.any(x < 0) or np.any(x >= CLASSES):
        raise ValueError("window bigram alignment or vocabulary mismatch")
    counts = np.full((CLASSES, CLASSES), smoothing, dtype=np.float64)
    np.add.at(counts, (x, y), 1.0)
    return counts / counts.sum(axis=1, keepdims=True)

