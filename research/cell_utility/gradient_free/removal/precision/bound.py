"""A conservative conditional margin certificate for fixed, nonnegative ridge features.

The certificate uses a trusted binary64 moment cache. See README for magnitude,
rounding and source-membership assumptions. This is not an interval library.
"""
from dataclasses import dataclass

import numpy as np

MAX_ROWS, MAX_DELETIONS, MAX_WIDTH = 15000, 512, 769
MAX_NORM = 10.
PAD = 1.+1e-9
TINY = 1e-30


def gamma(operations, bits):
    amount = operations*2.**(-bits)
    return amount/(1.-amount)


def check_input(x, y, z):
    """Verify data-side hypotheses once. Row and version membership are external."""
    if (x.shape[0] > MAX_ROWS or x.shape[1] > MAX_WIDTH or x.shape[1] != z.shape[1]
            or len(y) != x.shape[0] or y.dtype != np.float64 or not np.isin(y, [0., 1.]).all()
            or not np.all(y.sum(axis=1) == 1.)):
        raise ValueError("wrong data geometry")
    for design in (x, z):
        if (design.dtype != np.float64 or design.format != "csr" or not design.has_canonical_format
                or not np.isfinite(design.data).all() or np.any(design.data < 0.)
                or np.max(design.multiply(design).sum(axis=1)) >= (MAX_NORM-0.01)**2):
            raise ValueError("noncanonical, signed or oversized feature row")


def max_column_norm(matrix):
    return float(np.sqrt(np.max(np.sum(matrix*matrix, axis=0)))*PAD+TINY)


@dataclass(frozen=True)
class Audit:
    weights: np.ndarray
    residual: np.ndarray
    radius: float


def audit(gram, rhs, weights):
    """Bound max_j ||w_j-w*_j||_2, where star is the exact real ridge target."""
    d = len(gram)
    if (d > MAX_WIDTH or gram.shape != (d, d) or weights.shape != rhs.shape or len(rhs) != d
            or gram.dtype != np.float64 or rhs.dtype != np.float64):
        raise ValueError("invalid cache geometry or precision")
    w = weights.astype(np.float64, copy=False)
    residual = rhs-gram @ w
    # Nonnegative features and targets. Addition and deletion errors are
    # bounded relative to the ORIGINAL moments, even after cancellations.
    g = gamma(2*(MAX_ROWS+MAX_DELETIONS)+8, 53)
    h = gamma(2*d+4, 53)
    uncertainty = (2.*g+(1.+2.*g)*h)
    a_bound = d+MAX_ROWS*MAX_NORM**2
    c_bound = MAX_ROWS*MAX_NORM
    guard = uncertainty*(a_bound*max_column_norm(w)+c_bound)
    radius = (max_column_norm(residual)+guard)*PAD+TINY
    if not np.isfinite(radius):
        raise ArithmeticError("nonfinite audit")
    return Audit(w, residual, radius)


@dataclass(frozen=True)
class Rows:
    l1: np.ndarray
    nnz: np.ndarray

    @classmethod
    def prepare(cls, z):
        return cls(np.asarray(z.sum(axis=1)).ravel()*PAD+TINY, np.diff(z.indptr))


def score(x, weights):
    logits = x @ weights
    if logits.dtype != weights.dtype or not np.isfinite(logits).all():
        raise ArithmeticError("nonfinite or promoted scores")
    top = np.partition(logits, -2, axis=1)[:, -2:].astype(np.float64)
    return np.argmax(logits, axis=1), top[:, 1]-top[:, 0]


def threshold(meta, anchor, deployed):
    """Required top-two gap. The difference term includes actual int8 decode error."""
    if deployed.dtype not in (np.float32, np.float64) or deployed.shape != anchor.weights.shape:
        raise ValueError("incompatible weights")
    bits = 24 if deployed.dtype == np.float32 else 53
    delta = float(np.max(np.abs(anchor.weights-deployed)))
    largest = float(np.max(np.abs(deployed)))
    rounding = gamma(2*meta.nnz+4, bits)*largest
    bound = MAX_NORM*anchor.radius+meta.l1*(delta+rounding)
    if not np.isfinite(bound).all():
        raise ArithmeticError("invalid threshold")
    return 2.*bound*PAD+TINY
