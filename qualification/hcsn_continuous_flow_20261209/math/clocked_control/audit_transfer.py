"""Check contact derivatives, shared-control cotangents and independent resolvent differences."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import time

import numpy as np

from . import analytic as ref
from . import transfer as T

HERE = Path(__file__).resolve().parent


def peak(x):
    return float(np.max(np.abs(x)))


def check_batch(rng, x, a, channels):
    out = T.forward(x, a)
    b = np.vectorize(ref.wall)(a)
    reward, risk = channels
    expected = np.stack(np.broadcast_arrays(-reward.value(x, b), risk.value(x, b), b, x-b), axis=-1)
    error = peak(out-expected)
    dx = rng.uniform(-1., 1., np.shape(x))
    da = rng.uniform(-1., 1., np.shape(a))
    h = 1.e-5
    fd = (T.forward(x+h*dx, a+h*da)-T.forward(x-h*dx, a-h*da))/(2*h)
    tangent = T.jvp(x, a, dx, da)
    directional = peak(fd-tangent)
    v = rng.normal(size=out.shape)
    gx, ga = T.vjp(x, a, v)
    shape_ok = np.shape(x) == np.shape(gx) and np.shape(a) == np.shape(ga)
    adjoint = peak(np.sum(tangent*v)-np.sum(gx*dx)-np.sum(ga*da))
    return dict(shape=list(out.shape), reset_shape=list(np.shape(ga)), error=error,
                directional=directional, adjoint=adjoint, minimum_distance=float(np.min(abs(x-b))),
                passed=bool(shape_ok and error < 1e-10 and directional < 1e-7 and adjoint < 1e-10))


def contact():
    a = np.linspace(.21, .49, 19)
    x = T.forward(0., a)[..., 2]
    slope = peak(T.jvp(x, a, 1., 0.)[..., :2])
    rows = []
    for h in [1e-3, 1e-4, 1e-5, 1e-6]:
        errors = []
        for dx, da in [(1., 0.), (0., 1.), (1., -.5)]:
            fd = (T.forward(x+h*dx, a+h*da)-T.forward(x-h*dx, a-h*da))/(2*h)
            errors.append(peak(fd-T.jvp(x, a, dx, da)))
        rows.append(dict(h=h, errors=errors, error=max(errors)))
    return dict(contact_slope=slope, rows=rows,
                passed=bool(slope < 1e-12 and rows[-1]['error'] < min(2e-6, rows[0]['error']/100)))


def green(x, a, channels):
    def values(u, t):
        pair = []
        walls = []
        for sign, obj in zip((-1, 1), channels):
            wall = ref.solve(obj.source, obj.K, t)
            walls.append(wall)
            pair.append(sign*ref.evaluation(obj.source, obj.K, wall, t, u))
        return np.array([*pair, np.mean(walls), u-np.mean(walls)])
    h = 1.e-5
    errors = []
    for dx, da in [(1., 0.), (0., 1.)]:
        fd = (values(x+h*dx, a+h*da)-values(x-h*dx, a-h*da))/(2*h)
        errors.append(peak(fd-T.jvp(x, a, dx, da)))
    return dict(x=x, a=a, errors=errors, passed=bool(max(errors) < 1.e-6))


def run():
    pin = HERE/'TRANSFER_MANIFEST.json'
    for path, digest in json.loads(pin.read_text())['sources'].items():
        if sha256((HERE.parent/path).read_bytes()).hexdigest() != digest:
            raise ValueError(path)
    z, _ = ref.spectral_root()
    channels = [ref.Analytic(.25, 0., z), ref.Analytic(2., .008, z)]
    rng = np.random.default_rng(52026)
    x = rng.uniform(-.7, .95, (127, 1))
    x[::3] -= 2.
    a = rng.uniform(.24, .46, (1, 7))
    batch = [check_batch(rng, x, a, channels), check_batch(rng, x, .35, channels),
             check_batch(rng, .25, a, channels)]
    boundary = contact()
    resolvent = [green(x, a, channels) for x in [-.99, .1] for a in [.28, .43]]
    invalid = [(1.01, .3), (np.nan, .3), (0., .19), (0., .51), (0., np.inf)]
    rejected = 0
    for pair in invalid:
        try:
            T.forward(*pair)
        except ValueError:
            rejected += 1
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(), batch=batch, contact=boundary,
                green=resolvent, rejected=rejected,
                passed=bool(rejected == len(invalid) and all(
                    v['passed'] for v in batch+[boundary]+resolvent)))


if __name__ == '__main__':
    start = time.perf_counter()
    dst = HERE/(sys.argv[1] if len(sys.argv) > 1 else 'TRANSFER_RESULT.json')
    if dst.parent != HERE:
        raise ValueError('local output only')
    result = run()
    result['seconds'] = time.perf_counter()-start
    with dst.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result['passed'], result['seconds'])
    if not result['passed']:
        raise SystemExit(1)

