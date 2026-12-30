"""One-layer, one-head causal Transformer for the frozen intent comparison.

Only the event embedding table carries intent knowledge. No labels, pretraining,
sentence data, or integer-sum fallback. All positions run through both residuals.
"""
from functools import lru_cache
import math
import numpy as np

D = 150
MAX_EVENTS = 1017
_MAX_WEIGHT = 12
_U = 2.0**-53

# Bias-free matrices. Distinct arrays count as distinct dense slots.
_READ = np.zeros(D, dtype=np.float64)
_Q = np.zeros((D,D), dtype=np.float64)
_K = np.zeros_like(_Q)
_V = np.eye(D, dtype=np.float64)
_O = np.eye(D, dtype=np.float64)
_UP = np.concatenate((_V, -_V), axis=1)
_DOWN = _UP.T.copy()
_HEAD = .5 * np.eye(D, dtype=np.float64)
_FIXED = (_READ, _Q, _K, _V, _O, _UP, _DOWN, _HEAD)
for _x in _FIXED:
    _x.flags.writeable = False


def _validate(weight):
    if (not isinstance(weight, np.ndarray) or weight.dtype != np.dtype(np.int64)
            or weight.ndim != 2 or weight.shape[1] != D or weight.shape[0] > MAX_EVENTS):
        raise ValueError("int64 event table with at most 1017 rows and 150 classes required")
    if weight.size and (weight.min() < -_MAX_WEIGHT or weight.max() > _MAX_WEIGHT):
        raise ValueError("event coefficients must be in [-12,12]")


def parameters(weight):
    """Count all stored scalar slots, explicitly distinguishing fixed constants."""
    _validate(weight)
    fixed = sum(x.size for x in _FIXED)
    nonzero = sum(int(np.count_nonzero(x)) for x in _FIXED)
    return dict(knowledge=weight.size, fixed=fixed, total=fixed+weight.size,
                fixed_nonzero=nonzero, total_nonzero=nonzero+int(np.count_nonzero(weight)))


def error_bound(n):
    """Absolute binary64 readout error bound under round-to-nearest."""
    if not 0 <= n <= MAX_EVENTS:
        raise ValueError("outside the event budget")
    z = (2*(n+1)+4)*_U
    return _MAX_WEIGHT*n*z/(1.-z)


@lru_cache(maxsize=32)
def _future(length):
    mask = np.triu(np.ones((length,length),dtype=bool),k=1)
    mask.flags.writeable = False
    return mask


def _forward(weight, active):
    """Uncorrected class channels at every token, including the zero read token."""
    _validate(weight)
    if (not isinstance(active,list) or len(active) > len(weight)
            or any(isinstance(i,(bool,np.bool_)) or not isinstance(i,(int,np.integer))
                   or i < 0 or i >= len(weight) for i in active)
            or len(set(active)) != len(active)):
        raise ValueError("active must list distinct in-range zero-based event IDs")
    length = len(active)+1
    x = np.empty((length,D),dtype=np.float64)
    x[:-1] = weight[active]
    x[-1] = _READ
    q, k, v = x @ _Q, x @ _K, x @ _V
    logits = (q @ k.T) / math.sqrt(D)
    logits[_future(length)] = -np.inf
    logits -= logits.max(axis=1, keepdims=True)
    attention = np.exp(logits)
    attention /= attention.sum(axis=1, keepdims=True)
    h = x + (attention @ v) @ _O
    hidden = np.maximum(h @ _UP, 0.)
    return (h + hidden @ _DOWN) @ _HEAD


def _quantize(corrected, n):
    if not np.isfinite(corrected).all():
        raise ArithmeticError("nonfinite readout")
    rounded = np.rint(corrected)
    if (np.max(np.abs(corrected-rounded)) > error_bound(n)
            or np.max(np.abs(rounded)) > _MAX_WEIGHT*n):
        raise ArithmeticError("readout exceeds certified range or rounding tolerance")
    return rounded.astype(np.int64)


def scores(weight, active):
    """Return a fresh int64 vector of 150 class scores after a full forward pass."""
    out = _forward(weight,active)
    return _quantize(out[-1]*len(out), len(active))
