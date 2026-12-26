"""Cached FP64 HCSN kernels for the width-16 HX model from ../flow.py."""

import ctypes as ct
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

import flow


HERE = Path(__file__).resolve().parent
H = 16
FLAGS = ["-std=c++17", "-O3", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror",
         "-fPIC", "-shared"]
CFG = np.array([flow.D, flow.DT, flow.RATE, flow.RHO, flow.SCALE, flow.DRIVE,
                flow.C0, flow.P0, .8, .65])
TABLE = np.ascontiguousarray(np.column_stack((flow._CALL.c.T, flow._PANIC.c.T)))
for spline in (flow._CALL, flow._PANIC):
    np.testing.assert_array_equal(spline.x, np.arange(5121) / 1024)
if TABLE.shape != (5120, 8) or TABLE.dtype != np.float64:
    raise ValueError("unexpected HX spline coefficient layout")
TABLE.flags.writeable = False
CFG.flags.writeable = False


class Native:
    """Build and load the two fixed-width CPU kernels once per process."""

    def __init__(self, compiler="c++"):
        with TemporaryDirectory(dir=HERE) as temp:
            target = Path(temp) / "layer.so"
            subprocess.run([compiler, *FLAGS, str(HERE / "layer.cpp"), "-o", str(target)],
                           check=True)
            self.lib = ct.CDLL(str(target))
        arr = np.ctypeslib.ndpointer(np.float64, flags=("C_CONTIGUOUS", "ALIGNED"))
        out = np.ctypeslib.ndpointer(np.float64, flags=("C_CONTIGUOUS", "ALIGNED", "WRITEABLE"))
        self.lib.hx_forward.argtypes = [ct.c_size_t, ct.c_size_t, arr, arr, arr, arr, out, out, out]
        self.lib.hx_forward.restype = ct.c_int
        self.lib.hx_backward.argtypes = [ct.c_size_t, ct.c_size_t, arr, arr, arr, arr, out]
        self.lib.hx_backward.restype = None

    def forward(self, pre, w):
        n, t, width = pre.shape
        if n < 1 or t < 1 or width != H or w.shape != (H, H):
            raise ValueError("expected nonempty width-16 preactivation and recurrent matrix")
        m = np.empty((n, t + 1, H))
        cache = np.empty((3, n, t, H))
        stats = np.empty(5)
        rc = self.lib.hx_forward(n, t, CFG, TABLE, pre, w, m, cache, stats)
        if rc:
            raise FloatingPointError(f"HX forward left its numerical domain ({rc})")
        return m, cache, stats

    def backward(self, w, cache, dfeatures):
        planes, n, t, width = cache.shape
        if (n < 1 or t < 1 or width != H or w.shape != (H, H) or
                planes != 3 or dfeatures.shape != (n, 2 * H)):
            raise ValueError("invalid cache, gradient or matrix shape")
        du = np.empty((n, t, H))
        self.lib.hx_backward(n, t, CFG, w, cache, dfeatures, du)
        return du


def indexed(x):
    """Direct-index vectorized cubic with identical coefficients to layer.cpp."""
    z = np.maximum(x, 0.)
    if not np.all(z <= 5):
        raise FloatingPointError("margin outside the verified lookup range")
    cell = np.minimum((z * 1024).astype(np.intp), 5119)
    u = z - cell / 1024
    a, b, c, d, e, f, g, h = TABLE[cell].transpose(2, 0, 1)
    call = ((a * u + b) * u + c) * u + d
    panic = ((e * u + f) * u + g) * u + h
    return call, panic, (3 * a * u + 2 * b) * u + c, (3 * e * u + 2 * f) * u + g


class CachedNumpy:
    """Single-forward NumPy layer with saved activations for its reverse pass."""

    def __init__(self, lookup=flow.forces):
        self.lookup = lookup

    def forward(self, pre, w):
        n, t, width = pre.shape
        rest, dt, rate, rho, scale, drive, c0, p0, k, g = CFG
        x = np.full((n, width), rest)
        a = np.zeros_like(x)
        m = np.zeros((n, t + 1, width))
        crossings = np.zeros_like(x, dtype=int)
        low = high = rest
        cache = []
        for j in range(t):
            v = np.tanh(pre[:, j] + m[:, j] @ w)
            c, p, dc, dp = self.lookup(x)
            cache.append((v, dc, dp))
            regen = g * (p - p0)
            nx = x + dt * (-(x - rest) - k * (c - c0) - regen + a + drive * v)
            a = a + dt * rate * (regen - a)
            m[:, j + 1] = (1 - rho) * m[:, j] + rho * (nx - rest) / scale
            crossings += (x > 0) & (nx <= 0)
            low, high = min(low, nx.min()), max(high, nx.max())
            x = nx
        stats = np.array([crossings.sum(), (crossings > 0).sum(),
                          (crossings >= 2).sum(), low, high])
        return m, cache, stats

    def backward(self, w, cache, dfeatures):
        _, dt, rate, rho, scale, drive, _, _, k, g = CFG
        t = len(cache)
        mean, dm = dfeatures[:, :H] / t, dfeatures[:, H:]
        dx, da = np.zeros_like(dm), np.zeros_like(dm)
        du = np.empty((len(dm), t, H))
        for j in reversed(range(t)):
            v, dc, dp = cache[j]
            dm = dm + mean
            dx = dx + (rho / scale) * dm
            du[:, j] = dt * drive * (1 - v * v) * dx
            dm = (1 - rho) * dm + du[:, j] @ w.T
            dx, da = (dx * (1 - dt * (1 + k * dc + g * dp)) + da * (dt * rate * g * dp),
                      dt * dx + (1 - dt * rate) * da)
        return du


def forward(backend, p, x):
    """Common projections and readout. Tape is reused by backward."""
    pre = x @ p["win"] + p["b"]
    m, cache, stats = backend.forward(pre, p["w"])
    wire = m[:, 1:]
    features = np.concatenate((wire.mean(axis=1), wire[:, -1]), axis=1)
    return features @ p["out"] + p["bias"], (x, m, cache, features), stats


def backward(backend, p, tape, dy, *, input_grad=False):
    """Common trainable parameter gradients and optional input gradient."""
    x, m, cache, features = tape
    du = backend.backward(p["w"], cache, dy @ p["out"].T)
    flat = du.reshape(-1, H)
    grads = dict(out=features.T @ dy, bias=dy.sum(axis=0),
                 win=x.reshape(-1, x.shape[-1]).T @ flat, b=du.sum((0, 1)),
                 w=m[:, :-1].reshape(-1, H).T @ flat)
    if input_grad:
        grads["X"] = du @ p["win"].T
    return grads
