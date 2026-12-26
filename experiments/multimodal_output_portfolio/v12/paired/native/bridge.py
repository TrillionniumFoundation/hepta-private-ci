"""Single-threaded compiled equivalent of planner.plan, with a frozen fit."""
import ctypes
from pathlib import Path
import subprocess

import numpy as np

SOURCE = Path(__file__).with_name("policy.cpp")
FLAGS = ["-O3", "-std=c++17", "-march=native", "-ffp-contract=off", "-fPIC", "-shared"]


def build(folder):
    so = Path(folder) / "policy.so"
    subprocess.run(["g++", *FLAGS, str(SOURCE), "-o", str(so)], check=True)
    fn = ctypes.CDLL(str(so.resolve())).plan_pairs
    buf = ctypes.c_void_p
    fn.argtypes = [ctypes.c_size_t, buf, buf, buf, ctypes.c_double, ctypes.c_double,
                   ctypes.c_int, ctypes.c_int, buf, buf]
    fn.restype = None
    return fn


class NativePlan:
    def __init__(self, fn, model):
        self.fn = fn
        self.edge = np.array(model["edge"], dtype=np.float64, order="C")
        p, q = (np.asarray(model[k], dtype=np.float64) for k in ("prob", "posterior"))
        low = np.asarray(model["coarse"], dtype=np.float64)
        if (p.shape != (4, 16, 4) or q.shape != p.shape or low.shape != p.shape[:2]
                or self.edge.shape != (4, 15) or not np.isfinite(self.edge).all()
                or not np.all(np.diff(self.edge, axis=-1) >= 0)
                or not np.allclose(p.sum(-1), 1., rtol=0, atol=1e-14)
                or any(not ((a >= 0) & (a <= 1)).all() for a in (p, q, low))):
            raise ValueError("invalid fitted model")
        fine = np.sum(p*q, axis=-1, keepdims=True)
        self.table = np.ascontiguousarray(np.concatenate((low[..., None], fine, p, q-fine), -1))
        self.table.flags.writeable = self.edge.flags.writeable = False

    def __call__(self, coarse, eta=3., balanced=False, commit_only=False):
        x = np.ascontiguousarray(coarse, dtype=np.float64)
        if (x.ndim != 4 or x.shape[1:] != (2, 4, 4) or not len(x)
                or not np.isfinite(x).all() or not 0 <= eta <= 10):
            raise ValueError("invalid initial state")
        n = len(x)
        out = np.empty((n, 1 if commit_only else 35), dtype=np.uint8)
        pr = np.empty((n, 1 if commit_only else 2), dtype=np.float64)
        base = 0. if eta == 0 else np.exp(.45*eta)
        self.fn(n, self.table.ctypes.data, self.edge.ctypes.data, x.ctypes.data,
                base, np.expm1(.55*eta/4), int(not commit_only), int(bool(balanced)),
                out.ctypes.data, pr.ctypes.data)
        result = dict(static=out[:, 0], price=pr[:, 0])
        if not commit_only:
            if np.any(pr[:, 1] > pr[:, 0]+2e-12):
                raise ArithmeticError("optional feedback increased price")
            result.update(dynamic_price=pr[:, 1],
                          dynamic=(out[:, 1], out[:, 3:19].reshape(n, 4, 4)),
                          reallocate=(out[:, 2], out[:, 19:].reshape(n, 4, 4)))
        return result
