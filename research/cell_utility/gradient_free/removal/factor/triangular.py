"""No dense inverse. Rows and the old state are trusted to refer to the same head."""
from contextlib import contextmanager
import ctypes
from dataclasses import dataclass
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg import cho_solve, cholesky

from .. import algebra

SOURCE = Path(__file__).with_name("rank_one.c")
FLAGS = ("-std=c11", "-O3", "-fPIC", "-ffp-contract=off", "-shared")


@dataclass(frozen=True)
class Head:
    r: np.ndarray | None
    w: np.ndarray

    def __post_init__(self):
        if self.w.ndim != 2 or not np.isfinite(self.w).all():
            raise ValueError("invalid weights")
        if self.r is not None and (self.r.shape != (len(self.w), len(self.w))
                                   or not np.isfinite(self.r).all()
                                   or np.any(self.r.diagonal() <= 0)):
            raise ValueError("invalid factor")


@contextmanager
def kernel():
    """Compile the checked-in kernel in an isolated directory, with no persisted binary."""
    with TemporaryDirectory(prefix="factor-") as tmp:
        path = Path(tmp)/"update.so"
        subprocess.run(["cc", *FLAGS, str(SOURCE), "-o", str(path), "-lm"], check=True)
        lib = ctypes.CDLL(str(path))
        arrays = np.ctypeslib.ndpointer(dtype=np.float64, ndim=2, flags=("C_CONTIGUOUS",
                                                                       "ALIGNED", "WRITEABLE"))
        lib.edit_rows.argtypes = [arrays, arrays, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_int]
        lib.edit_rows.restype = ctypes.c_size_t
        yield lib.edit_rows


def upper(gram):
    return np.ascontiguousarray(cholesky(gram, lower=False))


def solve(gram, rhs):
    r = upper(gram)
    return Head(r, cho_solve((r, False), rhs))


def correction(head, r, u, v, sign):
    """A_new * (W_new-W) = sign * U.T @ (V-U@W)."""
    errors = v-u @ head.w
    if len(u) < v.shape[1]:
        delta = cho_solve((r, False), u.T) @ errors
    else:
        delta = cho_solve((r, False), u.T @ errors)
    return Head(r, head.w+sign*delta)


def reassemble(head, u, v):
    return correction(head, upper(head.r.T @ head.r-u.T @ u), u, v, -1)


def edit(fn, head, u, v, sign=-1):
    """Remove (sign=-1) or restore (sign=1) rows, always on a private copy."""
    r = head.r
    if (r is None or r.ndim != 2 or u.ndim != 2 or v.ndim != 2
            or r.shape != (u.shape[1], u.shape[1]) or not u.size or not v.size
            or head.w.shape != (u.shape[1], v.shape[1]) or len(v) != len(u)
            or any(a.dtype != np.float64 for a in (r, head.w, u, v)) or sign not in (-1, 1)):
        raise ValueError("incompatible update")
    updated = r.copy(order="C")
    failed = fn(updated, u.copy(order="C"), u.shape[1], len(u), sign)
    if failed:
        raise np.linalg.LinAlgError(f"rank edit failed at pivot {failed}")
    return correction(head, updated, u, v, sign)


def subtract(gram, rhs, delta):
    return solve(gram-delta[0], rhs-delta[1])


def onsite(gram, rhs, u, v):
    return subtract(gram, rhs, algebra.moments(u, v))


def once(head, u, v):
    """Diagnostic for a single weight-only edit. Cannot reuse as the next factor."""
    z = cho_solve((head.r, False), u.T)
    s = np.eye(len(u))-u @ z
    coeff = cho_solve((upper((s+s.T)*0.5), False), u @ head.w-v)
    return Head(None, head.w+z @ coeff)
