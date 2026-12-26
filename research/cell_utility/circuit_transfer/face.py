"""Role-specific residual adapters with a frozen, unrestricted token readout."""
from copy import copy
from types import SimpleNamespace
from dataclasses import dataclass
from fractions import Fraction
import numpy as np
from scipy.optimize import linprog

from projection_select import p, tr

MODES = ("binary", "hidden", "joint", "shuffle")
Q = 1 << 24


def permutation():
    return np.random.Generator(np.random.PCG64(24680)).permutation(512)


def shuffled(m):
    clone = copy(m)
    clone.embed = m.embed[permutation()]
    clone.embed.flags.writeable = False
    return clone


def geometry(enc):
    u = enc.u
    all_u = enc.net.unembed
    other = np.delete(all_u, enc.labels, axis=0)
    contrasts = u[:-1]-u[-1]
    inverse = np.linalg.solve(contrasts @ contrasts.T, contrasts)
    box = np.vstack([np.eye(64), -np.eye(64)])
    # Equal scores on allowed rows, gap at least one, minimum infinity norm.
    res = linprog(np.r_[np.zeros(64), 1],
                  A_ub=np.vstack([np.c_[other-u[0], np.zeros(len(other))],
                                  np.c_[box, -np.ones(len(box))]]),
                  b_ub=np.r_[-np.ones(len(other)), np.zeros(len(box))],
                  A_eq=np.c_[contrasts, np.zeros(len(contrasts))], b_eq=np.zeros(len(contrasts)),
                  bounds=(None, None), method="highs")
    tr.require(res.success, "no shared face")
    base = res.x[:64]
    base = base - (base @ contrasts.T) @ inverse
    gap = (u[0]-other) @ base
    tr.require(np.min(gap) > .9999 and np.max(np.abs(contrasts @ base)) < 1.e-11, "face gap")
    return Face(inverse, base, gap, u[0]-other)


@dataclass
class Face:
    inverse: np.ndarray
    base: np.ndarray
    gap: np.ndarray
    against: np.ndarray

    def compile(self, readout, mode, factor):
        w = readout.astype(float)/Q
        k = w.shape[1]
        if mode == "binary":
            w[-1] += np.arange(k-1, -1, -1)/(2*k*Q)
        theta = (w[:, :-1]-w[:, -1:]) @ self.inverse
        scores = theta @ self.against.T
        bound = scores[-1].copy()
        if mode != "hidden":
            bound += np.minimum(scores[:64], 0).sum(0)
        if mode != "binary":
            bound -= factor*np.linalg.norm(scores[-65:-1], axis=0)
        gain = max(0., float(((1-bound)/self.gap).max()))
        theta[-1] += gain*self.base
        return theta, gain


def features(enc, rows, mode, factor):
    tr.require(mode in MODES and factor in (1, 4, 16), "features")
    parts = []
    if mode != "hidden":
        parts.append(np.array([r.x for r in rows], dtype=float))
    if mode != "binary":
        h = enc.batch([SimpleNamespace(x=row.x, y=0) for row in rows]).h
        tr.require(np.max(np.linalg.norm(h, axis=1)) <= 8.000001, "norm")
        parts.append(h*(factor/8))
    return np.column_stack([*parts, np.ones(len(rows))])


def train(enc, rows, mode, factor):
    x = features(enc, rows, mode, factor)
    y = np.eye(len(enc.u))[[r.y for r in rows]]
    role = np.array([r.x[0] for r in rows])
    parts = []
    for r in range(2):
        a, b = x[role == r], y[role == r]
        fit = np.linalg.solve(a.T @ a + 4*np.eye(a.shape[1]), a.T @ b)
        parts.append(np.rint(fit*Q).astype(np.int64))
    if mode == "binary":
        heads = tr.train(tr.block(rows, len(enc.u)), separate=True)
        np.testing.assert_array_equal(heads, parts)
    return np.stack(parts)


def forward(enc, rows, mode, factor, w, adapter):
    x = features(enc, rows, mode, factor)
    role = np.array([r.x[0] for r in rows])
    logits = np.empty((len(rows), 512))
    readout = np.empty((len(rows), len(enc.u)))
    for r in range(2):
        which = role == r
        readout[which] = x[which] @ w[r]
        logits[which] = enc.net.logits(x[which] @ adapter[r])
    return logits, readout


def as_scaled(a):
    """Exact common power-of-two denominator for the stored binary64 array."""
    pairs = [float(x).as_integer_ratio() for x in a.ravel()]
    den = max(t[1] for t in pairs)
    return np.array([v*(den//d) for v, d in pairs], dtype=object).reshape(a.shape), den


def certify_binary(u_all, labels, theta, w):
    """Over the entire Boolean cube. Integer interval checks on the deployed coefficients."""
    tr.require(theta.shape == (65, 64) and w.shape == (65, len(labels)), "binary head")
    v, d = as_scaled(theta)
    u, b = as_scaled(u_all)
    common = d*b
    actual = v @ u.T
    others = np.delete(actual, labels, axis=1)
    gap = actual[:, labels[0], None]-others
    minimum = min(gap[-1]+np.minimum(gap[:-1], 0).sum(0))
    # True action differences are exact multiples of 1/(2*k*Q), including the tie bias.
    k = len(labels)
    den = 2*k*Q
    q = w.astype(object)*(2*k)
    q[-1] += np.arange(k-1, -1, -1, dtype=object)
    err = (actual[:, labels]-actual[:, labels[-1], None])*den-(q-q[:, -1:])*common
    max_err = max(np.abs(err).sum(0))
    # Conditional FP bound: binary64 nearest, normal finite operations, <=65 and <=64
    # term dot products, one elementwise division by any common finite positive RMS.
    magnitude = max(np.abs(v).sum(0) @ np.abs(u.T))
    declared = Fraction(2*max_err, common*den)
    arithmetic = Fraction(2*magnitude, common*(1 << 44))
    outside = Fraction(minimum, common)
    inside = Fraction(1, den)
    return dict(non_action_bound=float(outside), tie_step=float(inside),
                contrast_error_bound=float(declared), two_score_roundoff=float(arithmetic),
                exact=bool(declared < inside and outside > 0),
                double_conditional=bool(declared+arithmetic < inside and arithmetic < outside))
