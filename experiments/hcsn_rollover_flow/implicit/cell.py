"""Continuous nodal Hermite reconstruction of the sequence.quote float32 table."""
import hashlib
import json
from pathlib import Path

import numpy as np

from flow.kernel import GRID, SCALE, coeff
from moving.kernel import Moving
from sequence import quote


def source():
    # Reproduce quote.build without generating CUDA, then compare actual training bytes.
    a, r, da, dr = Moving(kappa=quote.KAPPA).channels(GRID)
    table = np.column_stack((coeff(1+.25*a/(1+a), .25*da/(1+a)**2),
                             coeff(quote.GAIN*r/1.5, quote.GAIN*dr/1.5))).astype("<f4")
    digest = hashlib.sha256(table.tobytes()).hexdigest()
    with Path(quote.__file__).with_suffix(".jsonl").open() as f:
        recorded = json.loads(next(f))["table"]
    if (table.shape, SCALE, quote.CENTER, digest) != ((4096, 8), 256, .05, recorded):
        raise ValueError("The local quote table differs from the recorded training table")
    return table, digest


def stitch(a, b):
    """Power coefficients with value and scaled slope shared across each knot."""
    p, q, _, _ = a
    y, z, _, _ = b
    return p, q, 3*(y-p)-2*q-z, q+z-2*(y-p)


def join(table):
    fixed = table.astype(float)
    for j in (0, 4):
        a = fixed[:, j:j+4]
        a[:-1] = np.stack(stitch(a[:-1].T, a[1:].T), axis=1)
    return fixed


RAW, DIGEST = source()
TABLE = join(RAW)
LEFT, RIGHT = -8.-quote.CENTER, 8.-quote.CENTER
EPS = .0135


def channels(s, table=TABLE):
    """Return C(s)=sK, r(s), C'(s), r'(s), excluding the learned multiplier rho."""
    t = (np.asarray(s, dtype=float) + quote.CENTER + 8.) * SCALE
    if not np.all((0 <= t) & (t <= len(table))):
        raise ValueError("Outside the closed interpolation interval")
    i = np.minimum(t.astype(int), len(table)-1)
    x = t-i
    k, b, c, d, r, q, m, n = np.moveaxis(table[i], -1, 0)
    k = k + x*(b+x*(c+x*d))
    r = 1.5*(r + x*(q+x*(m+x*n)))
    return k*s, r, k+s*SCALE*(b+x*(2*c+x*3*d)), 384*(q+x*(2*m+x*3*n))


R0 = channels(0.)[1]


def _solve(s, h, u, delta, rho, eps):
    # delta and eps may both be negative for reverse time.
    a, b = delta/2, eps/2
    mid = np.asarray(s, dtype=float)
    lo, hi = LEFT, RIGHT
    for attempt in range(68):
        call, risk, dc, dr = channels(mid)
        loss = (rho*risk-h)/(1+b)
        gap = (mid-s) + a*(call+loss-u)
        if np.max(np.abs(gap)) <= 3.e-15:
            return 2*mid-s, h+eps*loss
        lo = np.where(gap < 0, mid, lo)
        hi = np.where(gap > 0, mid, hi)
        if attempt < 8:
            new = mid-gap/(1+a*(dc+rho*dr/(1+b)))
            keep = (new >= lo) & (new <= hi)
            mid = np.where(keep, new, .5*(lo+hi))
        else:
            mid = .5*(lo+hi)
    raise ArithmeticError("No midpoint found in table or residual above tolerance")


def _params(delta, rho, eps):
    if not (np.all((.0 < delta) & (delta <= .75)) and
            np.all((rho >= .0) & (rho <= 2.)) and 0 < eps <= EPS):
        raise ValueError("Outside certified positive step and gain bounds")


def step(s, h, u, delta, rho, eps=EPS):
    """Advance all lanes. The invariant box in README is sufficient, not required."""
    _params(delta, rho, eps)
    return _solve(s, h, u, delta, rho, eps)


def reverse(s1, h1, u, delta, rho, eps=EPS):
    """Recover the previous state from a known successor and control on the image."""
    _params(delta, rho, eps)
    return _solve(s1, h1, u, -delta, rho, -eps)


def prescribe(s, h, s1, delta, rho, eps=EPS):
    """Unconstrained drive and the only compatible slow successor for a requested s1."""
    _params(delta, rho, eps)
    call, risk, _, _ = channels(.5*(s+s1))
    loss = (rho*risk-h)/(1+eps/2)
    return (s1-s)/delta + call + loss, h+eps*loss


def preactivation(u, gate):
    """Invert .55*tanh(preactivation)*gate at a specified open input gate."""
    if not np.all((gate > 0) & (gate < 2) & (np.abs(u) < .55*gate)):
        raise ValueError("Infeasible drive without clipping")
    return np.arctanh(u/(.55*gate))


def vjp(s, h, u, delta, rho, s1, h1, vs, vh, eps=EPS):
    """Pull back one transition with fixed eps, returning ds, dh, du, ddelta, drho per lane."""
    _params(delta, rho, eps)
    a, b = delta/2, eps/2
    call, r, dc, dr = channels(.5*(s+s1))
    flow = rho*r-.5*(h+h1)
    top = 1+a*(dc+rho*dr)
    det = (1+b)*(1+a*dc)+a*rho*dr
    qs = ((1+b)*vs+b*rho*dr*vh)/det
    qh = (a*vs+top*vh)/det
    return (2*qs-vs, 2*qh-vh, delta*qs, qs*(u-call-flow),
            r*(eps*qh-delta*qs))
