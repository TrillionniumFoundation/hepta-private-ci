"""Directly specified zero-centered HCSN operator for 8 x 24 paired traces."""
from pathlib import Path
import math
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stem import advance

DT, SCALE, GAIN, DEPTH = 2.0, 0.5, 1.25, 12
MODES = ("flow", "linear", "reset", "negative", "remainder", "no_anchor")


def frame():
    h = np.ones((1, 1))
    while h.shape[0] < 32:
        h = np.block([[h, h], [h, -h]])
    return h[:, :24].copy() / math.sqrt(32)


E = frame()
E.flags.writeable = False


def zero_coefficients():
    """Closed-form equilibrium and first variation of one held event at zero."""
    A, U, W = 469 / 2474, 2944 / 11133, 640 / 3711
    y = 0.825
    r = math.exp(-y)
    d = 1 - r
    poly = A * (2+r) + U * (3+2*r+r*r)
    c = d*d*poly + W * (y*r**4-d)
    assert 0 < c < 1
    cp = -2*d*r*poly + d*d*(A*r+U*(2*r+2*r*r)) + W*((4*y-1)*r**4+r)
    p = (1+3*y) * math.exp(-3*y)
    pp = 9*y * math.exp(-3*y)
    h = (0.625+0.5*y)*r*r
    hp = (0.75+y)*r*r
    lam = 0.5+h
    a = 0.5/lam
    ap = -a*hp/lam
    b = (3*c+9*p+4*h*a)/16
    bp = (3*cp+9*pp+4*(hp*a+h*ap))/16
    db, da = math.exp(-0.75*DT), math.exp(-lam*DT)
    g = (0.75/4)*h*(da-db)/(0.75-lam)
    state = np.array([[db, g], [0., da]])
    drive = (np.eye(2) - state) @ np.array([bp, ap])
    return (b, a), state, drive, (cp, pp, hp, h, ap)


REST, STATE, DRIVE, DERIV = zero_coefficients()
STATE.flags.writeable = DRIVE.flags.writeable = False


def bounds():
    """Real arithmetic bounds in max over time of per-event Euclidean norm."""
    A, U, W = 469/2474, 2944/11133, 640/3711
    lo, hi = 0.825-SCALE, 0.825+SCALE
    c1 = 0.5*(3*A+6*U) + (4/27)*(A+4*U) + W*(math.exp(-2)+1)
    p1 = 3/math.e
    h1 = (0.75+lo)*math.exp(-2*lo)
    hmax = (0.625+0.5*lo)*math.exp(-2*lo)
    hmin = (0.625+0.5*hi)*math.exp(-2*hi)
    a1 = h1/(0.5+hmin)
    b1 = (3*c1+9*p1+4*h1+4*hmax*a1)/16
    cp, pp, hp, h, ap = DERIV
    b0 = (abs(3*cp+9*pp+4*REST[1]*hp)+4*h*abs(ap))/16
    return dict(c1=c1, p1=p1, h1=h1, hmin=hmin, hmax=hmax, a1=a1, b1=b1,
                linear_b1=b0, q=GAIN*SCALE*b1, q_linear=GAIN*SCALE*b0,
                q_remainder=GAIN*SCALE*(b1+b0))


# Conservative rounded constants, checked against the derived bounds on import.
LIMITS = dict(flow=0.71, negative=0.71, reset=0.71, no_anchor=0.71,
              linear=0.21, remainder=0.91)
assert bounds()["q"] < 0.71 and bounds()["q_linear"] < 0.21 and bounds()["q_remainder"] < 0.91


def tangent_matrix(t):
    """Per-channel time matrix D Phi(0), valid for all finite sequence lengths."""
    impulse = np.empty(t)
    v = DRIVE.copy()
    for k in range(t):
        impulse[k] = v[0]*SCALE
        v = STATE @ v
    delay = np.arange(t)[:, None] - np.arange(t)[None, :]
    return np.where(delay >= 0, impulse[delay], 0.)


def linear_solve(z):
    """Exact linearized fixed point via one small lower-triangular system."""
    z = checked(z)
    t = z.shape[1]
    transfer = np.linalg.solve(np.eye(t)-GAIN*tangent_matrix(t), np.eye(t))
    return transfer @ z


def checked(x):
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 3 or not x.size or not 1 <= x.shape[1] <= 8 or x.shape[2] != 24:
        raise ValueError("expected nonempty [batch, 1..8, 24] features")
    if not np.isfinite(x).all():
        raise ValueError("expected finite values")
    return x


def phi(z, reset=False):
    """Reinitialize the hidden states per depth, preserve time within a layer."""
    z = checked(z)
    n, t, _ = z.shape
    drive = SCALE*np.tanh(z @ E.T)
    both = np.concatenate([drive, -drive], axis=0)
    b, a = (np.full((2*n, 32), x) for x in REST)
    output = np.empty((n, t, 32))
    for i in range(t):
        if reset:
            b.fill(REST[0])
            a.fill(REST[1])
        b, a = advance(both[:, i], b, a, DT)
        if not ((b >= 0).all() and (b <= 1).all() and (a >= 0).all() and (a <= 1).all()):
            raise ArithmeticError("state outside unit box")
        output[:, i] = 0.5*(b[:n]-b[n:])
    return output @ E


def branch(x, mode):
    if mode not in MODES:
        raise ValueError("unknown mode")
    if mode == "linear":
        return GAIN*(tangent_matrix(x.shape[1]) @ x)
    y = phi(x, reset=mode == "reset")
    if mode == "remainder":
        y -= tangent_matrix(x.shape[1]) @ x
    return (-GAIN if mode == "negative" else GAIN)*y


def time_norm(x):
    return np.linalg.norm(x, axis=2).max(axis=1)


def solve(z, mode="flow", depth=DEPTH):
    """Return finite-depth result, fixed-point defect and Euclidean error per row."""
    z = checked(z)
    if type(depth) is not int or not 1 <= depth <= 256:
        raise ValueError("invalid depth")
    anchor = z if mode != "no_anchor" else 0.
    x = z
    steps = []
    for _ in range(depth):
        nxt = anchor + branch(x, mode)
        steps.append(float(time_norm(nxt-x).max()))
        x = nxt
    defect = time_norm(x - (anchor + branch(x, mode)))
    radius = math.sqrt(z.shape[1])*defect/(1-LIMITS[mode])
    if not np.isfinite(radius).all():
        raise ArithmeticError("invalid residual")
    return x, radius, dict(max_steps=steps, max_defect=float(defect.max()),
                           max_euclidean_radius=float(radius.max()))
