"""CPU-only PFT line control for an HCSN head, using the pinned HIA Q24 primitive."""
import base64
import ctypes
import hashlib
import math
from pathlib import Path
import platform
import tempfile

import numpy as np

if __package__:
    from .exact_admission import confirm
else:
    from exact_admission import confirm


Q = 1 << 24
ELF_SHA256 = "1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536"
CORE_PATH = Path("research/hcsn_foundation_20261227/hia/q24_lerp.so.base64")


def repository_file(relative):
    for directory in Path(__file__).resolve().parents:
        candidate = directory / relative
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(str(relative))


def _word(value):
    if type(value) is not int or not 0 <= value <= Q:
        raise ValueError("expected Python int in [0, 2**24]")
    return value


def _matrix(value):
    x = np.asarray(value)
    if x.ndim != 2 or x.dtype.kind not in "fui" or not np.isfinite(x).all():
        raise ValueError("expected finite real matrix")
    x = np.asarray(x, dtype=np.float64)
    if x.size and np.abs(x).max() > 1e20:
        raise ValueError("outside supported linear profile")
    return x


def _pair(old, target):
    a, b = np.asarray(old), np.asarray(target)
    if (a.shape != b.shape or not a.size or a.dtype != np.float32 or b.dtype != np.float32
            or not np.isfinite(a).all() or not np.isfinite(b).all()):
        raise ValueError("expected equal nonempty finite Float32 tensors")
    return a, b


def protected_target(old, keys, desired, protect, *, rcond=1e-10, atol=1e-6):
    """Construct a minimum-norm hard edit in the complement of protected rows.

    A caller wanting a bias term appends 1 to each key and the bias to the head.
    Unreachable constraints and failed post-rounding residuals are rejected.
    """
    w, x, y, p = map(_matrix, (old, keys, desired, protect))
    if (not w.size or not x.size or x.shape[1] != w.shape[1] or p.shape[1] != w.shape[1]
            or y.shape != (len(x), len(w)) or np.asarray(old).dtype != np.float32
            or not 0 < rcond < 1 or not 0 <= atol <= 1):
        raise ValueError("invalid projection profile")
    _, singular, vt = np.linalg.svd(p, full_matrices=False)
    rank = int(np.sum(singular > rcond * singular.max(initial=0.0)))
    v = vt[:rank]
    free = x - (x @ v.T) @ v
    u, s, vt = np.linalg.svd(free, full_matrices=False)
    # Compare with the original key scale to avoid magnifying residual
    # roundoff when the projected design has no attainable directions.
    keep = s > rcond * np.linalg.norm(x, ord=2)
    residual = y - x @ w.T
    step = (vt[keep].T / s[keep]) @ (u[:, keep].T @ residual)
    candidate = w + step.T
    if not np.isfinite(candidate).all() or np.max(np.abs(candidate)) > 1e20:
        raise ValueError("unresolved weights")
    result = candidate.astype(np.float32)
    delta = result.astype(np.float64) - w
    if (np.max(np.abs(x @ delta.T - residual)) > atol or
            np.abs(p @ delta.T).max(initial=0.0) > atol):
        raise ValueError("unreachable or unresolved after rounding")
    return result


class NativeGate:
    """No optimizer or GPU. Loads only the previously qualified ELF bytes."""
    def __init__(self, path=None):
        if platform.system() != "Linux" or platform.machine() not in ("x86_64", "AMD64"):
            raise OSError("pinned HIA ELF requires Linux x86-64")
        source = Path(path) if path is not None else repository_file(CORE_PATH)
        raw = base64.b64decode(source.read_bytes().strip(), validate=True)
        if hashlib.sha256(raw).hexdigest() != ELF_SHA256:
            raise ValueError("HIA binary identity differs")
        with tempfile.TemporaryDirectory(prefix="hia-q24-") as directory:
            copy = Path(directory) / "kernel.so"
            copy.write_bytes(raw)
            self._lib = ctypes.CDLL(str(copy))
        self._lerp = self._lib.q24_lerp
        self._lerp.argtypes = [ctypes.c_uint64] * 3
        self._lerp.restype = ctypes.c_uint64
        self.native_calls = 0

    def lerp(self, a, b, t):
        result = self._lerp(_word(a), _word(b), _word(t))
        self.native_calls += 1
        return result

    def cap(self, confidence, risk):
        """Equivalent to the checked arithmetic in q24_admission.hepta."""
        return self.lerp(0, _word(confidence), Q - _word(risk))

    def mix(self, old, target, q24):
        """One native interpolation per changed interior coordinate.

        Normalize each signed difference by an exact power of two. Endpoint
        copies are exact, including signed zero. No changes to either input.
        """
        a, b = _pair(old, target)
        t = _word(q24)
        if t == 0 or t == Q:
            return (a if t == 0 else b).copy()
        out = a.copy()
        changed = a != b
        start, stop = a[changed].astype(np.float64), b[changed].astype(np.float64)
        d = stop - start
        m, exponent = np.frexp(np.abs(d))
        words = np.floor(m * Q).astype(np.uint32)
        increments = np.fromiter((self.lerp(0, int(w), t) for w in words),
                                 dtype=np.float64, count=words.size)
        step = np.ldexp(increments, exponent - 24)
        value = start + np.copysign(step, d)
        out[changed] = np.clip(value, np.minimum(start, stop), np.maximum(start, stop))
        return out

    def edit(self, old, target, keys, desired, protect, *, penalty=0.0,
             tolerance=1e-6, budget=1.0, confidence=Q, risk=0):
        """Constrained line search with fresh post-quantization checks.

        The budget is a bound on the Frobenius norm. The tolerance bounds the
        maximum absolute protected-output shift. Float64 estimates screen candidates.
        Only changes passing exact checks of the stored F32 values against
        the supplied machine numbers are accepted. Reported costs are approximate.
        """
        a, b = _pair(old, target)
        w, goal, x, y, p = map(_matrix, (a, b, keys, desired, protect))
        if (not x.size or x.shape[1] != w.shape[1] or p.shape[1] != w.shape[1] or
                y.shape != (len(x), len(w))):
            raise ValueError("wrong key or output shape")
        for value in (penalty, tolerance, budget):
            if type(value) not in (int, float) or not 0 <= value <= 1e20:
                raise ValueError("invalid control bound")
        calls = self.native_calls
        cap = self.cap(confidence, risk)
        delta = goal - w
        need, response = y - x @ w.T, x @ delta.T
        gain = float(np.sum(response * need))
        energy = float(np.sum(delta**2))
        curvature = float(np.sum(response**2) + penalty * energy)
        drift = float(np.abs(p @ delta.T).max(initial=0.0))
        before = float(np.sum(need**2))
        fraction = max(0.0, gain / curvature) if curvature > 0 else 0.0
        limit = min(cap / Q, budget / math.sqrt(energy) if energy else 1.0,
                    tolerance / drift if drift else 1.0)
        t = math.floor(min(fraction, limit) * Q)
        record = dict(accepted=False, fraction_q24=0, cap_q24=cap,
                      confidence_q24=confidence, risk_q24=risk,
                      budget=budget, tolerance=tolerance, penalty=penalty,
                      sse_before=before, sse_after=before, energy=0.0,
                      max_protected_shift=0.0, trials=[])
        chosen = a.copy()
        while t > 0:
            candidate = self.mix(a, b, t)
            actual = candidate.astype(np.float64) - w
            cost = float(np.sum(actual**2))
            shift = float(np.abs(p @ actual.T).max(initial=0.0))
            after = float(np.sum((y - x @ candidate.astype(np.float64).T)**2))
            record["trials"].append(dict(step_q24=t, sse=after, shift=shift, cost=cost))
            if (shift <= tolerance and math.sqrt(cost) <= budget
                    and after + penalty * cost < before):
                checks = confirm(a, candidate, x, y, p, penalty=penalty,
                                 budget=budget, tolerance=tolerance)
                record["trials"][-1]["exact"] = checks
                if not all(checks.values()):
                    t //= 2
                    continue
                chosen = candidate
                record.update(accepted=True, fraction_q24=t, energy=cost,
                              sse_after=after, max_protected_shift=shift)
                break
            t //= 2
        record["native_calls"] = self.native_calls - calls
        return chosen, record
