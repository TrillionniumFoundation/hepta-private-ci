"""Positive unit-DC memory with an optional HIA fixed-point state transition.

The positive log grid is the construction of
tools/hcsn/theta_memory_20261229/memory.py (from_tolerance). For finite
piecewise-constant input, each mode solves dq/dtheta = lambda*(x-q).
The survival mixture represents the step deficit. Its derivative, with
sign reversed, is the impulse kernel. This is a declared neural clock.

HIA calls the retained Linux x86-64 q24_lerp operator. The hia48 profile
uses this same native operation for the high limb, with low limbs, extraction,
rounding, spectral coefficients and averaging on the host. No code generation,
GPU, network, or automatic fallback. Fixed inputs from hepta-private-ci
cd79f5edd17f6e50c24c00702c6d1b12644d28ad.
"""
import base64
import ctypes
import hashlib
import math
import os
from pathlib import Path
import platform
import tempfile

import numpy as np


Q = 1 << 24
ELF = "research/hcsn_foundation_20261227/hia/q24_lerp.so.base64"
ASM = "tools/hcsn/foundation_20261227/hia/q24_lerp.hepta"
CORE = "tools/hcsn/foundation_20261227/hia/q24_lerp.core.json"
ELF_SHA = "1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536"
ASM_SHA = "4e3740e8a9a6267c7ba2619bbef57ebaff4b7f31d6c6f58a806626b842d96931"
CORE_SHA = "5320c8d41fc9213dd3c26d53f050e09944931425044ec07af6cd3dae7e2a7b04"


def _native_lerp():
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
        raise OSError("The retained HIA operator requires Linux x86-64")
    root = os.getenv("HEPTA_REPO_ROOT")
    roots = [Path(root)] if root else Path(__file__).resolve().parents
    repo = next((p for p in roots if (p / ELF).is_file()), None)
    if repo is None:
        raise FileNotFoundError(f"Set HEPTA_REPO_ROOT to checkout containing {ELF}")
    obj = base64.b64decode((repo / ELF).read_text("ascii").strip(), validate=True)
    for name, data, digest in (
        (ELF, obj, ELF_SHA),
        (ASM, (repo / ASM).read_bytes(), ASM_SHA),
        (CORE, (repo / CORE).read_bytes(), CORE_SHA),
    ):
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unrecognized HIA artifact {name}")
    with tempfile.TemporaryDirectory(prefix="theta-hia-") as folder:
        image = Path(folder) / "q24_lerp.so"
        image.write_bytes(obj)
        fn = ctypes.CDLL(str(image)).q24_lerp
        fn.argtypes = [ctypes.c_uint64] * 3
        fn.restype = ctypes.c_uint64
        return fn


def positive_grid(tolerance=0.01, rho=1.0):
    """Return rates, weights and a real-arithmetic bound on survival error."""
    if not 1e-12 <= tolerance <= 0.1 or not math.isfinite(rho) or rho <= 0:
        raise ValueError("Need tolerance in [1e-12,.1] and a positive finite rho")
    strip = math.pi / 6
    h = 2 * math.pi * strip / math.log1p(8 / (math.cos(strip) * tolerance))
    cutoff = math.log(16 * h / (math.pi * tolerance * -math.expm1(-h)))
    n = math.ceil(cutoff / h) - 1
    x = np.arange(-n, n + 1, dtype=np.float64) * h
    e = np.exp(-np.abs(x))
    weights = (2 * h / math.pi) * e / (1 + e * e)
    weights /= weights.sum()
    with np.errstate(over="ignore", under="ignore"):
        rates = np.exp(2 * (x + math.log(rho)))
    if not np.isfinite(rates).all() or np.any(rates <= 0):
        raise ValueError("rho causes invalid rate in binary64")
    weights.flags.writeable = rates.flags.writeable = False
    trapezoid = 2 / (math.cos(strip) * math.expm1(2 * math.pi * strip / h))
    tail = (4 * h / math.pi) * math.exp(-(n + 1) * h) / -math.expm1(-h)
    return rates, weights, 2 * (trapezoid + tail)


def _coarse(a, b, t, native):
    """All integer inputs are normalized unsigned Q24, possibly broadcast."""
    if native is None:
        return (a * (Q - t) + b * t) // Q
    if any(v.min() < 0 or v.max() > Q for v in (a, b, t)):
        raise ValueError("Invalid HIA input")
    ai, bi, ti = np.broadcast_arrays(a, b, t)
    # Conversion to Python integers keeps the unsigned ABI unambiguous.
    data = (native(int(i), int(j), int(k)) for i, j, k in zip(ai.flat, bi.flat, ti.flat))
    return np.fromiter(data, np.int64, count=ai.size).reshape(ai.shape)


def _wide(a, b, t, native):
    """Q48 interpolation with nearest-even rounding and signed int64 limbs.

    Write a=A*Q+u, b=B*Q+v, t=T*Q+l. The exact answer before rounding
    is A*(Q-T)+B*T + u + ((B-A)*l+(v-u)*T)/Q + (v-u)*l/Q**2.
    Reconstruct the first term from its HIA quotient and low residue.
    Divide the signed middle product before rescaling. All products and
    partial sums then have magnitude below 2**51, including b < a.
    """
    ah, al = np.divmod(a, Q)
    bh, bl = np.divmod(b, Q)
    th, tl = np.divmod(t, Q)
    top = _coarse(ah, bh, th, native) * Q + ((bh - ah) * th) % Q
    carry, rem = np.divmod((bh - ah) * tl + (bl - al) * th, Q)
    carry2, rem2 = np.divmod(rem * Q + (bl - al) * tl, Q * Q)
    whole = top + al + carry + carry2
    up = (2 * rem2 > Q * Q) | ((2 * rem2 == Q * Q) & (whole % 2 == 1))
    return whole + up


class ThetaMemory:
    """Stream an array of independent channels, retaining every decay mode.

    reset clears the episode, shape lock and error ledger. native_calls counts
    actual lifetime HIA scalar calls. State storage is modes * channel_count.
    """

    def __init__(self, tolerance=0.01, rho=1.0, backend="hia"):
        if backend not in ("f64", "q24", "hia", "q48", "hia48"):
            raise ValueError("Unknown theta backend")
        self.rates, self.weights, self.spectral_bound = positive_grid(tolerance, rho)
        self.backend = backend
        self.scale = Q * Q if backend in ("q48", "hia48") else Q
        self._fn = _native_lerp() if backend.startswith("hia") else None
        self.native_calls = 0
        self.reset()

    def reset(self):
        self._state = None
        self.mode_error = np.zeros_like(self.rates)

    @property
    def error_bound(self):
        """Real-arithmetic state error vs. identical stored gains, before F64 summation."""
        return float(self.weights @ self.mode_error)

    def step(self, x, dt=1.0):
        """One zero-order-hold interval in neural time with [0,1] drive."""
        if not math.isfinite(dt) or dt < 0:
            raise ValueError("Expected nonnegative finite duration")
        arr = np.asarray(x)
        if arr.dtype.kind not in "fiub" or arr.size == 0:
            raise ValueError("Drive must be a nonempty real array")
        x = np.asarray(arr, dtype=np.float64)
        if not np.isfinite(x).all() or x.min() < 0 or x.max() > 1:
            raise ValueError("Drive must be in [0,1]")
        shape = x.shape + (len(self.rates),)
        if self._state is not None and self._state.shape != shape:
            raise ValueError("Channel shape changed without reset")
        if self._state is None:
            self._state = np.zeros(shape, np.float64 if self.backend == "f64" else np.int64)
        with np.errstate(over="ignore", under="ignore"):
            g = -np.expm1(-self.rates * dt)
        if self.backend == "f64":
            self._state = self._state * (1 - g) + x[..., None] * g
            return np.asarray(self._state @ self.weights)
        scale = self.scale
        b = np.rint(x[..., None] * scale).astype(np.int64)
        t = np.rint(g * scale).astype(np.int64)
        lerp = _wide if scale == Q * Q else _coarse
        self._state = lerp(self._state, b, t, self._fn)
        if self._fn is not None:
            self.native_calls += self._state.size
        # E' <= (1-gq)*E + |g-gq|*|x-q| + gq*|x-xq| + rounding.
        # Uniform input bound is 1, nearest input error <= 0.5/scale.
        # Integer interpolation is exact at both gain endpoints.
        gq = t / scale
        rounding = (0.5 if scale == Q * Q else 1.0) / scale
        ulp_term = rounding * ((t != 0) & (t != scale))
        self.mode_error = np.minimum(
            1.0, (1 - gq) * self.mode_error + np.abs(g - gq) + 0.5 * gq / scale + ulp_term
        )
        return np.asarray((self._state / scale) @ self.weights)
