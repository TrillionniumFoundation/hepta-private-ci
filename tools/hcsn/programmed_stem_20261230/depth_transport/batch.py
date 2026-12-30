"""Pure NumPy projected depth transport. No text, checkpoint, SciPy or device calls."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROTOCOL = "6aa5b90b58bcb2ca0d464a0180f62ca76f654400a3934a9affea54a2539e4510"
PARAMETERS = "bcdb0225f957b6271274916a94538c708f194fa99bfeaa08410ffdd01556c533"


def _get(file, expected):
    data = file.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError("unexpected frozen input "+file.name)
    return data


P = json.loads(_get(HERE/"PARAMETERS.json", PARAMETERS))
_get(HERE/"PROTOCOL_ZH.md", PROTOCOL)
CP = json.loads(_get(ROOT/"tier_circuit/PARAMETERS.json", P["prior"]["tier_circuit/PARAMETERS.json"]))
# Only the pure NumPy grid and host Q48 integer limb arithmetic are used.
_get(ROOT/"hia_theta.py", P["prior"]["hia_theta.py"])
_spec = importlib.util.spec_from_file_location("_frozen_theta", ROOT/"hia_theta.py")
_theta = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_theta)
_wide = _theta._wide
_rates, _weights, _ = _theta.positive_grid()
_SCALE = 1 << 48
with np.errstate(under="ignore", over="ignore"):
    _gains = np.rint(-np.expm1(-_rates)*_SCALE).astype(np.int64)

VERSION = P["version"]
COLUMNS = tuple(P["columns"])
_WIN, _LOSE = np.asarray(CP["ordered_pairs"]).T
_H = np.eye(7)[:, _WIN]-np.eye(7)[:, _LOSE]
_H /= np.linalg.norm(_H, axis=1, keepdims=True)
_SIGMA = 7/64+1.e-6
_MAX_ROWS = 2048
_MAX_SAMPLES = 256


def _groups(rows):
    block, size = [], 0
    for row in rows:
        a = np.asarray(row)
        if (a.ndim != 2 or a.shape[1] != 7 or not 1 <= len(a) <= 512
                or a.dtype.kind not in "iuf" or a.dtype.itemsize > 8
                or not np.isfinite(a).all() or np.min(a) < 0 or np.max(a) > 16):
            raise ValueError("expected (n,7) finite real matrix in [0,16], n=1..512")
        if len(block) == _MAX_SAMPLES or size+len(a) > _MAX_ROWS:
            yield block
            block, size = [], 0
        # Own a copy, including when a generator reuses its mutable input buffer.
        block.append(np.array(a, dtype=np.float32, order="C", copy=True))
        size += len(a)
    if block:
        yield block


def _pack(block):
    lengths = np.array(list(map(len, block)))
    order = np.argsort(-lengths, kind="stable")
    offsets = np.cumsum(lengths)-lengths
    t = np.arange(lengths.max())
    valid = t[:, None] < lengths[order]
    index = (offsets[order]+t[:, None])[valid]
    q = np.vstack(block)[index].astype(np.float32)/16
    return q.astype(float), valid.sum(1), np.argsort(order)


def _flow(d, dt, counts, reset=False):
    """Bipolar boundary difference for all independent clocks at once."""
    stim = np.hstack((d, -d))
    z = .825-stim
    y = np.maximum(z, 0.)
    r, gap = np.exp(-y), -np.expm1(-y)
    call = gap*gap*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))
    call += (640/3711)*(y*(r*r)*(r*r)-gap)
    put = (1+3*y)*np.exp(-3*y)
    hit = np.where(z>=0, (.625+.5*y)*(r*r), 1-.375*np.exp(2*np.minimum(z, 0)))
    lam = .5+hit
    eq = .5/lam
    steady = (3*np.clip(call, 0, 1)+9*np.clip(put, 0, 1)+4*eq*hit)/16
    dt = np.asarray(dt, float)
    b = np.full((counts[0], 14, len(dt)), .5)
    a = b.copy()
    result = np.empty((len(d), 7, len(dt)))
    bstep = -np.expm1(-.75*dt)
    at = 0
    for n in counts:
        sl = slice(at, at+n)
        rate = lam[sl, :, None]
        w = np.abs(rate-.75)*dt
        ratio = np.divide(-np.expm1(-w), w, out=np.ones_like(w), where=w!=0)
        coupling = (.75*.25)*hit[sl, :, None]*dt*np.exp(-np.minimum(rate, .75)*dt)*ratio
        # States descend by sequence length. Inactive rows never reappear.
        b = b[:n]
        a = a[:n]
        if reset:
            b[:, :, 1:] = .5
            a[:, :, 1:] = .5
        b = b + bstep*(steady[sl, :, None]-b) + coupling*(a-eq[sl, :, None])
        a = a + (-np.expm1(-rate*dt))*(eq[sl, :, None]-a)
        result[sl] = b[:, :7]-b[:, 7:]
        at += n
    return result


def _gate(v, threshold):
    slope = CP["gate_slope"]
    return 1/(1+np.exp(-slope*(v-threshold)))-1/(1+np.exp(slope*threshold))


def _project(q, counts, preset, arm="prefix", trace=None):
    if arm not in P["controls"]:
        raise ValueError("unsupported control")
    width, n, m = P["presets"][preset]
    lo, hi = CP["duration_midpoints"]
    clocks = lo+(hi-lo)*(np.arange(m)+.5)/m
    write, read = CP["base_durations"]
    times = [write] if arm == "write_off" else np.r_[write, clocks]
    r = np.zeros_like(q)
    z = np.zeros((len(q), 7, m))
    for j in range(1, n+1):
        for even in (True, False):
            den = _SIGMA+(r*r).sum(1)/width+(z*z).reshape(len(q), -1).mean(1)/256
            rho = np.sqrt(_SIGMA/den)[:, None]
            v = rho*q
            d = CP["base_gain"]*v
            if not even:
                u = z.mean(2)
                if arm == "mismatch":
                    u = np.roll(u, -1, axis=1)
                factor = (0. if arm=="read_off" else 1. if arm=="original" else
                          2*n/(n+1) if arm=="uniform" else n/j)
                field = (u[:, None, :]*_H[None]).sum(2)
                effect = CP["feedback_gain"]*rho*(factor*field)
                d += effect
                if trace is not None:
                    trace.append((float(np.max(abs(z))), float(np.max(abs(effect))),
                                  float(np.max(abs(d-CP["base_gain"]*q)))))
            diff = _flow(d, times if even else [read], counts, arm=="reset_context" and even)
            r += diff[:, :, 0]/(2*n)
            if even and arm!="write_off":
                weak = _gate(v[:, _LOSE], CP["generic_threshold"])
                strong = _gate(v[:, _WIN], CP["specific_threshold"])
                z += (2/n)*(diff[:, _WIN, 1:]*weak[:, :, None]+diff[:, _LOSE, 1:]*strong[:, :, None])
    return 4*r


def _pool(y, counts):
    """Q48 with nearest-even rounding. Same 8-channel midpoint as the HIA path."""
    state = np.zeros((counts[0], 8, len(_rates)), dtype=np.int64)
    peak = np.full((counts[0], 7), -np.inf)
    acc = np.zeros_like(peak)
    at = 0
    for j, n in enumerate(counts):
        a = y[at:at+n]
        inp = np.full((n, 8), .5)
        inp[:, :7] += a/8
        if not np.isfinite(inp).all() or inp.min() < 0 or inp.max() > 1:
            raise ArithmeticError("theta input range")
        x = np.rint(inp[..., None]*_SCALE).astype(np.int64)
        state = _wide(state[:n], x, _gains, None)
        value = (state/_SCALE)@_weights
        memory = 8*(value[:, :7]-value[:, 7:])
        f = (.81*a+.19*memory)*(1+.08*np.exp(-j/4))
        peak[:n] = np.maximum(peak[:n], f)
        acc[:n] += f
        at += n
    return .72*peak+.28*acc


def score_batch(rows, preset="0.1B"):
    """Iterable of independent (1..512,7) score matrices -> (B,7) float64.

    The seven columns follow COLUMNS. No text, labels, suppression features or softmax.
    Scores are in original sentence order. Empty batches are supported.
    """
    if preset not in P["presets"]:
        raise ValueError("invalid preset")
    if isinstance(rows, (str, bytes)):
        raise ValueError("expected an iterable of matrices")
    blocks = []
    for block in _groups(rows):
        q, counts, inverse = _pack(block)
        out = _pool(_project(q, counts, preset), counts)[inverse]
        out[[not np.any(a) for a in block]] = 0.
        blocks.append(out)
    return np.vstack(blocks) if blocks else np.empty((0, 7), float)
