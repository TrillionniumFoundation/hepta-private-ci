"""Cubic Hermite interpolation of the stationary He–Xiong kernel."""
import sys
from functools import lru_cache
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from theory.hx import HX

END = 40
GRID = 256


def exact(m, risk):
    a, b, da, db = HX().channels(m, risk=risk)
    inv = np.exp(-np.maximum(m, 0.))
    return a * inv, b, (da - a) * inv, db


@lru_cache(None)
def table(risk):
    m = np.arange(END * GRID + 1) / GRID
    a, b, da, db = exact(m, risk)
    a[-1], b[-1], da[-1], db[-1] = 1., 0., 0., 0.
    coeff = []
    for value, slope in ((a, da), (b, db)):
        y = value[:-1]
        step = np.diff(value)
        left, right = slope[:-1] / GRID, slope[1:] / GRID
        coeff.extend([y, left, 3*step-2*left-right, left+right-2*step])
    return np.stack(coeff, axis=1)


@lru_cache(None)
def typed_table(risk, dtype):
    return table(risk).astype(dtype, copy=False)


def lookup(m, risk):
    u = np.clip(m * GRID, 0, END * GRID)
    i = np.minimum(u.astype(np.int32), END * GRID - 1)
    t = u - i.astype(m.dtype)
    a, j, k, l, b, p, q, r = np.moveaxis(typed_table(risk,m.dtype)[i], -1, 0)
    value = a + t * (j + t * (k + t*l))
    run = b + t * (p + t * (q + t*r))
    dv = GRID * (j + t * (2*k + t*3*l))
    dr = GRID * (p + t * (2*q + t*3*r))
    return value, run, dv, dr


def inspect(risk):
    # Evaluate extrema of each quadratic derivative on every cell.
    data = table(risk)
    maxima = []
    for j,k,l in (data[:,1:4].T, data[:,5:8].T):
        t = np.clip(np.divide(-k, 3*l, out=np.zeros_like(l), where=l!=0),0,1)
        slopes = np.array([j, j + 2*k + 3*l, j + t * (2*k + 3*t*l)]) * GRID
        maxima.append(float(np.max(np.abs(slopes))))
    report = dict(max_abs_dA=maxima[0], max_abs_dB=maxima[1],
                  internal_lipschitz_bound=max(.45 + .24 * maxima[0],.80 + .08 * maxima[1]))
    assert report['internal_lipschitz_bound'] < 1
    m = np.r_[np.linspace(-1,2,100001),np.linspace(2,42,50001)]
    truth = exact(m,risk)
    for dtype in (np.float64, np.float32):
        result = lookup(m.astype(dtype), risk)
        errors = [float(np.max(np.abs(x-y))) for x,y in zip(result,truth)]
        report[dtype.__name__+'_errors_A_B_dA_dB'] = errors
        assert max(errors) < 5e-6
    return report
