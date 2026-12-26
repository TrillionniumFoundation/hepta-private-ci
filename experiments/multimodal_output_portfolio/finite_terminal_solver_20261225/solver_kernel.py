"""Stable finite joint-law moment and its complete local pullback."""
from dataclasses import dataclass
import numpy as np
from solver_problem import ETA, readonly


def multiply(a, b):
    left, right = np.broadcast_arrays(np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64))
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        out = left*right
    if np.any(~np.isfinite(out)) or np.any((left != 0) & (right != 0) & (out == 0)):
        raise FloatingPointError("A nonzero credit product vanished or became nonfinite")
    return out


def weighted_squared_norm(value, weights):
    x = np.asarray(value, dtype=np.float64)
    w = np.asarray(weights, dtype=np.float64)
    maximum = np.max(abs(x), axis=-1)
    scaled = np.divide(x, maximum[..., None], out=np.zeros_like(x), where=maximum[..., None] != 0)
    norm = multiply(multiply(maximum, maximum), np.sum(scaled*scaled*w, axis=-1))
    if np.any((maximum != 0) & (norm == 0)):
        raise FloatingPointError("A nonzero weighted residual square vanished")
    return norm


@dataclass(frozen=True)
class Evaluation:
    problem: object
    point: np.ndarray
    difference: np.ndarray
    posterior: np.ndarray
    value: np.ndarray
    target_mean: np.ndarray


@dataclass(frozen=True)
class KernelBars:
    point: np.ndarray
    law_logits: np.ndarray
    support: np.ndarray
    coefficients: np.ndarray


def evaluate(problem, point):
    problem.validate()
    n, c, _, d = problem.shape
    point = np.asarray(point, dtype=np.float64)
    if point.shape != (n, c, d) or not np.all(np.isfinite(point)) or np.any(point < 0) or np.any(point > 1):
        raise ValueError("Point must be a finite candidate-specific output in the unit box")
    difference = point[:, :, None, :]-problem.support[:, None, :, :]
    scores = (np.log(problem.probabilities)[:, None, :] - ETA*problem.coefficients
              + ETA*np.sum(difference*difference*problem.weights, axis=-1))
    maximum = scores.max(axis=2, keepdims=True)
    exponential = np.exp(scores-maximum)
    if np.any(exponential == 0) or not np.all(np.isfinite(exponential)):
        raise FloatingPointError("A positive support likelihood underflowed or became nonfinite")
    total = exponential.sum(axis=2, keepdims=True)
    posterior = exponential/total
    if np.any(posterior == 0):
        raise FloatingPointError("A positive normalized support likelihood underflowed")
    value = (maximum[:, :, 0]+np.log(total[:, :, 0]))/ETA
    mean = np.empty((n, c, d), dtype=np.float64)
    for index in range(d):
        weighted = np.ascontiguousarray(exponential*problem.support[:, None, :, index])
        mean[:, :, index] = weighted.sum(axis=2)/total[:, :, 0]
    if not np.all(np.isfinite(value)) or np.any(mean < 0) or np.any(mean > 1):
        raise FloatingPointError("The finite moment left its numerical domain")
    return Evaluation(problem, *(readonly(x) for x in (point, difference, posterior, value, mean)))


def pullback(cache, value_bar, target_mean_bar):
    problem = cache.problem
    problem.validate()
    value_bar = np.asarray(value_bar, dtype=np.float64)
    target_mean_bar = np.asarray(target_mean_bar, dtype=np.float64)
    if value_bar.shape != cache.value.shape or target_mean_bar.shape != cache.point.shape:
        raise ValueError("Local cotangent shape mismatch")
    if not np.all(np.isfinite(value_bar)) or not np.all(np.isfinite(target_mean_bar)):
        raise ValueError("Nonfinite local cotangent")
    centered = problem.support[:, None, :, :]-cache.target_mean[:, :, None, :]
    scalar = np.sum(multiply(target_mean_bar[:, :, None, :], centered), axis=-1)
    score_bar = multiply(cache.posterior, value_bar[:, :, None]/ETA+scalar)
    diff_bar = multiply(multiply(2*ETA*problem.weights, score_bar[:, :, :, None]), cache.difference)
    direct_support = multiply(cache.posterior[:, :, :, None], target_mean_bar[:, :, None, :])
    logit_bar = score_bar-multiply(problem.probabilities[:, None, :], score_bar.sum(axis=2, keepdims=True))
    result = KernelBars(diff_bar.sum(axis=2), logit_bar.sum(axis=1),
                        (direct_support-diff_bar).sum(axis=1), -ETA*score_bar)
    if not all(np.all(np.isfinite(value)) for value in
               (result.point, result.law_logits, result.support, result.coefficients)):
        raise FloatingPointError("A complete local cotangent became nonfinite")
    return result
