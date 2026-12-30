"""CPU HCSN inference with verified HIA48 high limbs, per block and per sentence."""
import ctypes as ct
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT/"intent_stream"
ONLINE_SHA = "c8dd8e665abc2a4d56186d9e90b13bffe8b05cc861009cd14fc9d093b4ab9118"
if sha256((BASE/"online.py").read_bytes()).hexdigest() != ONLINE_SHA:
    raise ValueError("online HIA48 source mismatch")
sys.path.insert(0, str(BASE))
from online import MODEL, W, DT, TASKS, _template, _identity, select
from intent.weights import drive

K = 27
S = 1 << 48
CC = ("cc", "-O3", "-fPIC", "-shared", "-std=c11", "-Wall", "-Wextra", "-Werror",
      "-fno-fast-math", "-ffp-contract=off", "-fno-math-errno")
D, I, U, PTR = ct.c_double, ct.c_int64, ct.c_uint64, ct.c_void_p


class _Plan(ct.Structure):
    _fields_ = [("event", D*(2*17*4)), ("step", D), ("readout", D*3), ("pool", D*2),
                ("position", D*512), ("gain", I*K), ("weight", D*K),
                ("quant_error", D*K), ("input_error", D*K), ("rounding", D*K)]


class _State(ct.Structure):
    _fields_ = [("b", D*14), ("a", D*14), ("peak", D*7), ("sum", D*7),
                ("theta", I*(14*K)), ("error", D*K), ("n", U), ("calls", U)]


def coefficients(x):
    """Separate the stimulus-dependent constants from the two evolving states.
    Same order of elementary operations as stem.advance, including its z=0 limit.
    """
    z = .825-x
    y = np.maximum(z, 0.)
    r = np.exp(-y)
    d = -np.expm1(-y)
    call = d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))
    call += (640/3711)*(y*r**4-d)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(z>=0, (.625+.5*y)*r*r, 1-.375*np.exp(2*np.minimum(z, 0)))
    lam = .5 + hit
    eq = .5/lam
    steady = (3*np.clip(call,0,1)+9*put+4*eq*hit)/16
    w = abs(lam-.75)*DT
    h = np.divide(-np.expm1(-w),w,out=np.ones_like(w),where=w!=0)
    g = (.75*.25)*hit*DT*np.exp(-np.minimum(lam,.75)*DT)*h
    return np.stack((steady, g, eq, -np.expm1(-lam*DT)), axis=-1)


def _make_plan(theta):
    if (len(theta.rates) != K or theta.scale != S or DT != 1 or theta.backend != "hia48"
            or theta._fn is None):
        raise ValueError("wrong theta backend")
    p = _Plan()
    levels = np.arange(17, dtype=float)
    fields = coefficients(np.stack((levels, -levels))*MODEL["scale"])
    p.event[:] = fields.ravel()
    p.step = -np.expm1(-.75*DT)
    p.readout[:] = W
    p.pool[:] = [MODEL["peak"], MODEL["total"]]
    p.position[:] = 1+MODEL["early"]*np.exp(-np.arange(512)/4.)
    with np.errstate(over="ignore", under="ignore"):
        gains = -np.expm1(-theta.rates*DT)
    t = np.rint(gains*S).astype(np.int64)
    p.gain[:] = t
    p.weight[:] = theta.weights
    p.quant_error[:] = np.abs(gains-t/S)
    p.input_error[:] = 0.5*(t/S)/S
    p.rounding[:] = (0.5/S)*((t != 0) & (t != S))
    return p


class _Kernel:
    def __init__(self):
        self.theta = _template()
        self.plan = _make_plan(self.theta)
        # Keep the native function alive with the checked, shared template.
        self.high = ct.cast(self.theta._fn, PTR)
        self.identity = _identity().hex()
        self.plan_sha = sha256(bytes(self.plan)).hexdigest()
        with TemporaryDirectory(prefix=".compiled-", dir=HERE) as folder:
            obj = Path(folder)/"stream.so"
            subprocess.run([*CC, "-o", str(obj), str(HERE/"stream.c"), "-lm"], check=True)
            self.lib = ct.CDLL(str(obj))
        for name, cls in (("plan_bytes", _Plan), ("state_bytes", _State)):
            size = getattr(self.lib, name)
            size.restype = ct.c_size_t
            size.argtypes = []
            if size() != ct.sizeof(cls):
                raise ValueError("native layout mismatch")
        self.apply = self.lib.process
        self.apply.argtypes = [ct.POINTER(_State), ct.POINTER(_Plan), PTR, PTR,
                               ct.c_size_t, PTR, PTR, PTR]
        self.apply.restype = ct.c_int
        self.lerp = self.lib.verify_lerp
        self.lerp.argtypes = [PTR, PTR, ct.c_size_t, PTR]
        self.lerp.restype = ct.c_int
        self.static = self.lib.pool_only
        self.static.argtypes = [ct.POINTER(_Plan), PTR, ct.c_size_t, PTR]
        self.static.restype = ct.c_int


@lru_cache(maxsize=1)
def kernel():
    return _Kernel()


def _matrix(x):
    a = np.asarray(x)
    if (a.ndim != 2 or a.shape[1] != 7 or not 1 <= len(a) <= 512
            or a.dtype.kind not in "fiu"):
        raise ValueError("expected between one and 512 rows, seven scores per row")
    if a.dtype == np.float64 and a.flags.c_contiguous and a.flags.aligned:
        return a
    return np.require(a, np.float64, ["C", "A"])


def _report(scores, calls):
    idx = select(scores)
    return dict(intent=TASKS[idx] if idx >= 0 else None, scores=scores.tolist(),
                hia_theta_calls=calls, authority="DENY_ALL", executed=False)


def static_scores(rows):
    """C comparator with the frozen nonrecurrent readout."""
    a = _matrix(rows)
    out = np.empty(7)
    k = kernel()
    if k.static(k.plan, a.ctypes.data, len(a), out.ctypes.data):
        raise ValueError("invalid evidence or rounding mode")
    return out


def sensitive(y, n):
    """Conservative engineering trigger. Use ExactStream for exact projection."""
    a = np.sort(y)
    radius = (n+1)*1.e-13 + (n+1)**2*1.e-15
    return abs(a[-1]-1.e-10) <= radius or abs(a[-1]-a[-2]-1.e-10) <= 2*radius


class NearBoundary(ArithmeticError):
    """A score is close to the frozen decision threshold."""


class FastStream:
    """Mutable episode. Do not share one instance between concurrent writers."""
    __slots__ = ("_kernel", "_state", "_out")

    def __init__(self):
        self._kernel = kernel()
        self._state = _State()
        self._out = np.empty(7)

    @property
    def n(self):
        return self._state.n

    @property
    def calls(self):
        return self._state.calls

    def feed_score(self, row):
        self.feed_scores(np.asarray(row)[None, :])
        return self

    def feed_scores(self, rows):
        self._run(_matrix(rows))
        return self

    def _run(self, a, trace=None):
        k = self._kernel
        out = self._out.ctypes.data
        ret = k.apply(self._state, k.plan, k.high, a.ctypes.data, len(a), None, out, trace)
        if ret == 1:
            # The first pass checked the entire range, without changing state.
            # Evaluate coefficients in fixed-size blocks for noninteger inputs.
            for j in range(0, len(a), 32):
                x = a[j:j+32]
                field = np.ascontiguousarray(coefficients(np.stack((x, -x), axis=1)*MODEL["scale"]))
                ret = k.apply(self._state, k.plan, k.high, x.ctypes.data, len(x), field.ctypes.data, out, trace)
                if ret:
                    break
        if ret:
            raise ValueError("invalid size, range, rounding environment or state", ret)
        return self

    def scores(self):
        if not self.n:
            raise ValueError("empty episode")
        return self._out.copy()

    def result(self):
        y = self.scores()
        if sensitive(y, self.n):
            raise NearBoundary("ambiguous sum order, use ExactStream from the beginning")
        return _report(y, self.calls)


class ExactStream(FastStream):
    """Same HIA core, with the last projection in the reference NumPy order."""
    __slots__ = ()

    def result(self):
        return _report(self.scores(), self.calls)

    def feed_scores(self, rows):
        a = _matrix(rows)
        if self.n+len(a) > 512:
            raise ValueError("length")
        peak = np.ctypeslib.as_array(self._state.peak)
        total = np.ctypeslib.as_array(self._state.sum)
        pos = np.ctypeslib.as_array(self._kernel.plan.position)
        for start in range(0, len(a), 16):
            x = a[start:start+16]
            before = self.n
            trace = np.empty((len(x), 406))
            self._run(x, trace.ctypes.data)
            b = trace[:, :14].reshape(-1, 2, 7)
            r = trace[:, 14:28].reshape(-1, 2, 7)
            m = trace[:, 28:].reshape(-1, 2, 7, K) @ self._kernel.theta.weights
            v = np.stack((4*(b-.375), 2*(.75-r), 3*(m-.375)), axis=2)
            f = (W[None, :, None]*(v[:, 0]-v[:, 1])).sum(1)*pos[before:self.n, None]
            local = f.max(0)
            peak[:] = np.maximum(peak, local) if before else local
            total[:] = np.cumsum(np.vstack((total, f)), axis=0)[-1]
        self._out[:] = MODEL["peak"]*peak+MODEL["total"]*total
        return self


def exact_scores(rows):
    return ExactStream().feed_scores(rows).scores()


def scores(rows):
    return FastStream().feed_scores(rows).scores()


def classify(rows):
    """Replay the full input only when sensitive and count both sets of calls."""
    a = _matrix(rows)
    stream = FastStream().feed_scores(a)
    try:
        return stream.result()
    except NearBoundary:
        exact = ExactStream().feed_scores(a)
        return _report(exact.scores(), stream.calls + exact.calls)


def route(text):
    """Standard frozen tokenizer and address lookup followed by guarded scoring."""
    return classify(drive(text, MODEL))
