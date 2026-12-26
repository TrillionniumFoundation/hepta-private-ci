"""One fixed ridge critic and offline scoring. NumPy only; no PEN forward or I/O."""
import hashlib
import math
import struct
from fractions import Fraction
import numpy as np

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
MENU = ((8, 4), (6, 6), (4, 8))
MAGIC, ARTIFACT_BYTES = b"PNPCR001", 7776
EPS = Fraction(1, 512)


def need(ok, name):
    if not ok:
        raise ValueError(name)


def array(a, shape, dtype):
    need(type(a) is np.ndarray and a.shape == shape and a.dtype == np.dtype(dtype),
         "exact_array_shape_dtype")
    need(a.flags.c_contiguous, "contiguous_source_payload")
    return a


def labels_and_classes(classes, labels, n):
    array(classes, (n, 3, 2), "u1")
    array(labels, (n, 2), "u1")
    need(bool((classes <= 9).all()) and bool((labels <= 9).all()), "true_digit_class_range")
    return (classes == labels[:, None, :]).sum(axis=2, dtype=np.uint8)


def fit_once(feature_words, classes, labels, data_sha, checkpoint, work):
    """Exactly 512 fit pairs, lambda=1, no validation argument, no search or checkpoint choice."""
    need(callable(checkpoint) and type(work) is dict and not work, "fresh_fit_account")
    work.update(exp_calls=0, solve_attempts=0, solve_returns=0, completed=False)
    need(type(data_sha) is str and len(data_sha) == 64
         and all(c in "0123456789abcdef" for c in data_sha) and int(data_sha, 16) != 0,
         "fixed_complete_data_receipt_digest")
    array(feature_words, (512, 192), "<u4")
    correct = labels_and_classes(classes, labels, 512)
    x = feature_words.view("<f4").astype("<f8")
    need(bool(np.isfinite(x).all()), "finite_real_common_four_state")
    checkpoint()
    values = [1.0]
    for exponent in (-2.5, -5.0):
        work["exp_calls"] += 1
        values.append(math.exp(exponent))
    target = np.asarray(values, dtype="<f8")[correct]
    mean = x.mean(axis=0)
    scale = np.maximum(x.std(axis=0, ddof=0), 1e-6)
    z = (x - mean) / scale
    design = np.concatenate((z, np.ones((512, 1), dtype="<f8")), axis=1)
    gram = design.T @ design
    gram[np.arange(192), np.arange(192)] += 1.0
    rhs = design.T @ target
    need(bool(np.isfinite(gram).all()) and bool(np.isfinite(rhs).all()), "finite_normal_equations")
    checkpoint()
    work["solve_attempts"] += 1
    coefficients = np.linalg.solve(gram, rhs)
    work["solve_returns"] += 1
    need(coefficients.shape == (193, 3) and bool(np.isfinite(coefficients).all()),
         "finite_single_ridge_solution")
    weights = np.ascontiguousarray(coefficients.T, dtype="<f8")
    residue = float(np.max(np.abs(gram @ coefficients - rhs)))
    need(math.isfinite(residue), "finite_reported_normal_equation_residue")
