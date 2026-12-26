"""Log-boundary recurrent encoder and exact reverse pass of the discrete map.

The only recurrently transmitted quantity is m = 4 log(B / B0).
Physical log state = x + log(B0) + .25 m, with x defined in moving coordinates.
"""
import numpy as np
from scipy.interpolate import CubicHermiteSpline

from hx_reference import HX

HX0 = HX()
D = .32
DT = .38
RATE = .4
RHO = .65
SCALE = .25
DRIVE = .45
KINDS = ("hx", "linear", "no_call", "no_panic", "excitable", "leak")


def exact(x):
    """C, P, dC/dx, dP/dx from the financial reference solution."""
    equity, _, panic = HX0.channels(x)
    de, _, dp = HX0.channels_dx(x)
    return equity / (1 + equity), panic, de / (1 + equity)**2, dp


def _compile():
    # Entire positive range of the nonlinear mathematical model lies in [0, 5].
    grid = np.linspace(0, 5, 5121)
    c, p, dc, dp = exact(grid)
    return (CubicHermiteSpline(grid, c, dc, extrapolate=False),
            CubicHermiteSpline(grid, p, dp, extrapolate=False))


_CALL, _PANIC = _compile()


def forces(x):
    """C1 cubic interpolation of the two forces including their first derivatives."""
    z = np.maximum(x, 0.)
    if not np.all(z <= 5):
        raise FloatingPointError("invalid margin or outside the verified lookup range")
    return _CALL(z), _PANIC(z), _CALL(z, 1), _PANIC(z, 1)


C0, P0, DC0, DP0 = (float(v) for v in forces(D))


def init(kind, d, h, k, rng):
    if kind not in KINDS:
        raise ValueError(kind)
    params = dict(win=rng.normal(0, d**-.5, (d, h)), b=np.zeros(h),
                  out=rng.normal(0, (2*h)**-.5, (2*h, k)), bias=np.zeros(k))
    q, r = np.linalg.qr(rng.normal(size=(h, h)))
    params["w"] = q * np.sign(r.diagonal()) * .5
    return params


def run(kind, params, X, dy=None, *, kernel=forces, input_grad=False):
    """dy = d loss / d logits. Always return the full transmitted trajectory."""
    if kind not in KINDS:
        raise ValueError(kind)
    n, t, _ = X.shape
    h = len(params["b"])
    if not n or not t:
        raise ValueError("empty sequence or batch")
    x = np.full((n, h), D)
    a = np.zeros_like(x)
    m = np.zeros((n, t+1, h))
    hist = []
    crossings = np.zeros_like(x, dtype=int)
    low, high = D, D
    g = 0. if kind in ("no_panic", "leak") else 1.8 if kind == "excitable" else .65
    k = 0. if kind in ("no_call", "leak") else .8
    pre = X @ params["win"] + params["b"]
    for j in range(t):
        v = np.tanh(pre[:, j] + m[:, j] @ params["w"])
        if kind in ("linear", "leak"):
            c, p = C0 + DC0*(x-D), P0 + DP0*(x-D)
            dc, dp = DC0, DP0
        else:
            c, p, dc, dp = kernel(x)
        if dy is not None:
            hist.append((v, dc, dp))
        regen = g*(p-P0)
        nx = x + DT*(-(x-D)-k*(c-C0)-regen+a+DRIVE*v)
        a = a + DT*RATE*(regen-a)
        m[:, j+1] = (1-RHO)*m[:, j]+RHO*(nx-D)/SCALE
        crossings += (x > 0) & (nx <= 0)
        low, high = min(low, nx.min()), max(high, nx.max())
        x = nx

    wire = m[:, 1:]
    feats = np.concatenate((wire.mean(axis=1), wire[:, -1]), axis=1)
    logits = feats @ params["out"] + params["bias"]
    stats = dict(wire=wire, down_per_cell_step=float(crossings.mean()/t),
                 cells_crossing=float((crossings > 0).mean()),
                 repeat=float((crossings >= 2).mean()), low=float(low), high=float(high))
    if dy is None:
        return logits, feats, None, stats
    grads = dict(out=feats.T @ dy, bias=dy.sum(axis=0))
    mean, dm = np.split(dy @ params["out"].T, 2, axis=1)
    dx = np.zeros_like(x)
    da = np.zeros_like(a)
    du = np.empty_like(wire)
    for j in reversed(range(t)):
        v, dc, dp = hist[j]
        dm = dm + mean/t
        dx = dx + (RHO/SCALE)*dm
        du[:, j] = DT*DRIVE*(1-v*v)*dx
        dm = (1-RHO)*dm + du[:, j] @ params["w"].T
        dx, da = (dx*(1-DT*(1+k*dc+g*dp)) + da*(DT*RATE*g*dp),
                  DT*dx + (1-DT*RATE)*da)
    grads.update(win=X.reshape(n*t, -1).T @ du.reshape(n*t, h),
                 b=du.sum((0, 1)), w=m[:, :-1].reshape(n*t, h).T @ du.reshape(n*t, h))
    if input_grad:
        stats["dX"] = du @ params["win"].T
    return logits, feats, grads, stats
