"""Native single-precision triangular edits and signed 8-bit readout storage."""
from contextlib import contextmanager
import ctypes
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg import cho_solve

from .. import algebra
from ..factor import triangular as t


@contextmanager
def kernel():
    with TemporaryDirectory(prefix="ridge32-") as tmp:
        path = Path(tmp)/"rank32.so"
        source = Path(__file__).with_name("rank32.c")
        subprocess.run(["cc", *t.FLAGS, str(source), "-o", str(path), "-lm"], check=True)
        lib = ctypes.CDLL(str(path))
        arrays = np.ctypeslib.ndpointer(dtype=np.float32, ndim=2,
                                       flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
        lib.delete_row.argtypes = [arrays, arrays, ctypes.c_size_t]
        lib.delete_row.restype = ctypes.c_size_t
        yield lib.delete_row


def float32(*arrays):
    if any(x.dtype != np.float32 for x in arrays):
        raise ValueError("unexpected promotion")


def initialize(x, y):
    float32(x, y)
    gram, rhs = algebra.moments(x, y, 1.)
    state = t.solve(gram, rhs)
    float32(gram, rhs, state.r, state.w)
    return state


def remove(fn, state, u, v):
    if (state.r is None or u.shape != (1, len(state.w))
            or v.shape != (1, state.w.shape[1])):
        raise ValueError("expected one compatible row")
    float32(state.r, state.w, u, v)
    r = state.r.copy(order="C")
    bad = fn(r, u.copy(order="C"), len(r))
    if bad:
        raise np.linalg.LinAlgError(f"bad float32 pivot {bad}")
    z = cho_solve((r, False), u.T)
    w = state.w+z @ (u @ state.w-v)
    float32(z, w)
    return t.Head(r, w)


def quantize(w):
    float32(w)
    if not np.isfinite(w).all():
        raise ValueError("invalid model")
    scale = np.max(np.abs(w), axis=0)/np.float32(127.)
    scale[scale == 0] = 1.
    codes = np.clip(np.rint(w/scale), -127, 127).astype(np.int8)
    return codes, scale


def decode(codes, scale):
    if (codes.dtype != np.int8 or scale.dtype != np.float32 or scale.shape != (codes.shape[1],)
            or np.any(scale <= 0.) or not np.isfinite(scale).all()):
        raise ValueError("invalid quantization")
    return codes.astype(np.float32)*scale


def refine(state, residual):
    float32(state.r, state.w)
    delta = cho_solve((state.r, False), residual.astype(np.float32))
    float32(delta)
    return state.w.astype(np.float64)+delta.astype(np.float64)
