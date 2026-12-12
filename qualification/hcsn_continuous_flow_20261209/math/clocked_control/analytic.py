"""Common reset wall with analytic streams, equal discount and positive net restart quantities."""
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
from math import acosh, cosh, e, exp, sinh, tanh
import json
import sys
import time

import mpmath as mp
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from . import chain

HERE = Path(__file__).resolve().parent
ETA = 1.5 / (exp(.5) + .5 / e)


def spectral_root():
    """Enclose one simple complex root using an affine Taylor comparison."""
    iv = mp.iv
    iv.dps = 35
    t = iv.mpf('1.5') / (iv.exp(iv.mpf('.5')) + iv.mpf('.5') / iv.e)
    z = iv.mpc('1.94', '7.43')
    rad = iv.mpf('.02')
    w = 1 - t / iv.e
    offset = abs(1 + w*z - t*iv.exp(z))
    derivative = abs(w - t*iv.exp(z))
    tail = t * iv.exp(z.real + rad) * rad**2 / 2
    bound = (abs(z)+rad)*(abs(z+1)+rad)
    margin = iv.mpf('.75') - iv.mpf('.008')*bound
    cert = bool(offset < iv.mpf('.013') and derivative > iv.mpf('5.4')
                and tail < iv.mpf('.0012') and offset + tail < derivative*rad
                and bound < 62 and margin > iv.mpf('.25'))
    with mp.workdps(75):
        center = mp.mpc('1.94', '7.43')
        eta = mp.mpf('1.5') / (mp.exp(mp.mpf('.5')) + mp.mpf('.5') / mp.e)
        def F(z):
            return 1 + (1-eta/mp.e)*z - eta*mp.exp(z)
        root = mp.findroot(F, center, tol=mp.mpf('1e-70'))
        passed = bool(cert and abs(F(root)) < mp.mpf('1e-65')
                      and abs(root-center) < mp.mpf('.02'))
        info = dict(root=[mp.nstr(root.real, 70), mp.nstr(root.imag, 70)],
                    residual=float(abs(F(root))), offset=str(offset),
                    derivative=str(derivative), remainder=str(tail),
                    modulus_bound=str(bound), margin=str(margin), passed=passed)
        return complex(root), info


def wall(a):
    return 1-acosh(e*cosh(1-a))


def wall_derivative(a):
    return e*sinh(1-a)/sinh(1-wall(a))


@dataclass(frozen=True)
class Analytic:
    C: float
    eps: float
    z: complex

    @property
    def K(self):
        return (1-ETA)*self.C

    def u(self, y):
        return self.C-np.exp(.5*y)+self.eps*np.exp(self.z*y).real

    def uy(self, y):
        return -.5*np.exp(.5*y)+self.eps*(self.z*np.exp(self.z*y)).real

    def My(self, y):
        return -.75*np.exp(.5*y)+self.eps*(self.z*(1+self.z)*np.exp(self.z*y)).real

    def source(self, x):
        # Apply the physical-space generator directly, with y_xx = -sech^2(1-x).
        p = np.cosh(1-x)
        y = -np.log(p)
        dx = np.tanh(1-x)
        z = self.z
        return (self.C - np.exp(.5*y)*(1+.5/p**2-.25*dx**2)
                + self.eps*(np.exp(z*y)*(1+z/p**2-z**2*dx**2)).real)

    def value(self, x, b):
        y = -np.log(np.cosh(1-np.maximum(x, b)))
        beta = -np.log(np.cosh(1-b))
        return self.u(y) + np.exp(beta-y)*self.uy(beta)


def green(source, b, x):
    """Expected active-period loss up to the first hit under reflection at one."""
    y = max(x, b)
    if y == b:
        return 0.
    def kernel(v):
        return sinh(min(y, v)-b)*cosh(1-max(y, v))*source(v)/cosh(1-b)
    return quad(kernel, b, 1., points=[y], epsabs=1e-12, epsrel=1e-12)[0]


def evaluation(source, K, b, a, x):
    # No threshold prediction or closed-form continuation enters this calculation.
    M = (K+ETA*green(source, b, a))/(1-ETA*cosh(1-a)/cosh(1-b))
    return green(source, b, x) + M*cosh(1-max(x, b))/cosh(1-b)


def solve(source, K, a):
    def residual(b):
        normal = quad(lambda y: cosh(1-y)*source(y)/cosh(1-b), b, 1.,
                      epsabs=1e-12, epsrel=1e-12)[0]
        return normal - tanh(1-b)*evaluation(source, K, b, a, b)
    return brentq(residual, -.99, -.3, xtol=1e-13)


def trial(label, obj, a):
    b = wall(a)
    root = solve(obj.source, obj.K, a)
    errors = []
    for x in [.1, a, b+.01]:
        v = evaluation(obj.source, obj.K, root, a, x)
        errors.append(float(abs(v-obj.value(x, b))))
    net = evaluation(obj.source, obj.K, root, a, a)*(-1 if label == 'reward' else 1)
    best = obj.value(.1, b)
    regret = [float(evaluation(obj.source, obj.K, root+v, a, .1)-best) for v in [-.02, .02]]
    slope = None
    slope_error = None
    levels = []
    if min(abs(a-t) for t in [.2, .35, .5]) < 1e-9:
        h = 1e-5
        slope = (solve(obj.source, obj.K, a+h)-solve(obj.source, obj.K, a-h))/(2*h)
        slope_error = abs(slope-wall_derivative(a))
        for n in [200, 400, 800]:
            x, V, report = chain.solve(obj.source, obj.K, a, ETA, n)
            value_error = float(abs(V-obj.value(x, b)).max())
            wall_error = float(abs(report['midpoint']-b))
            ok = bool(report['contiguous'] and report['bellman'] < 1e-8 and
                      (n < 800 or (wall_error < 1.6*report['h'] and value_error < 1e-4)))
            levels.append(dict(**report, value_error=value_error, wall_error=wall_error, passed=ok))
    passed = bool(max([*errors, abs(root-b)]) < 1e-8 and net > 0 and min(regret) > 0
                  and (slope_error is None or slope_error < 1e-6)
                  and all(q['passed'] for q in levels))
    return dict(channel=label, a=a, b=b, solved=root, wall_error=abs(root-b),
                value_error=max(errors), net=float(net), regret=regret, slope=slope,
                slope_error=slope_error, levels=levels, passed=passed)


def run():
    pin = HERE/'ANALYTIC_MANIFEST.json'
    for path, digest in json.loads(pin.read_text())['sources'].items():
        if sha256((HERE.parent/path).read_bytes()).hexdigest() != digest:
            raise ValueError(path)
    root, cert = spectral_root()
    A, B = Analytic(.25, 0., root), Analytic(2., .008, root)
    rows = [trial(label, model, float(a)) for label, model in [('reward', A), ('risk', B)]
            for a in np.linspace(.2, .5, 31)]
    beta = -np.log(cosh(1-wall(.35)))
    ratios = [float(B.My(y)/A.My(y)) for y in [beta, beta+.5]]
    return dict(manifest=sha256(pin.read_bytes()).hexdigest(), spectral=cert,
                eta=ETA, fees=[A.K, B.K], derivative_ratios=ratios, rows=rows,
                passed=bool(cert['passed'] and all(q['passed'] for q in rows)
                            and abs(ratios[0]-ratios[1]) > .05))


if __name__ == '__main__':
    start = time.perf_counter()
    dst = HERE/(sys.argv[1] if len(sys.argv) > 1 else 'ANALYTIC_RESULT.json')
    if dst.parent != HERE:
        raise ValueError('local output only')
    result = run()
    result['seconds'] = time.perf_counter()-start
    with dst.open('x') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(result['passed'], result['seconds'])
    if not result['passed']:
        raise SystemExit(1)

