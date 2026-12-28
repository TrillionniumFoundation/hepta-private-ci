"""Offline convergence, independent first interval, ablations and exclusions."""
import argparse
import csv
from math import log, pi, sin
from pathlib import Path

import numpy as np
from scipy.optimize import brentq

from moving.kernel import Moving
from refractory.renew import OMEGA, PARAMS, T, THETA, WIDTH, inverse, solve


ROOT = Path(__file__).resolve().parent
E = np.eye(len(PARAMS))*1.e-4
X, W = np.polynomial.legendre.leggauss(48)
X, W = .5*(X+1), .5*W


def direct(p):
    """Independent t=.2 integral over birth times and original active ages."""
    tau, a, delay, beta, k, h, v = p
    t = .2
    assert t < min(tau, delay)
    R = lambda s: s+tau+a*np.sin(OMEGA*s)
    lo, hi = [brentq(lambda s: R(s)-y, -1., 0.) for y in (0., t)]
    s = lo+(hi-lo)*X
    mass = W*(hi-lo)*h*(1+v*s)
    m = 1+h*lo*(1+.5*v*lo)
    rates = h/(m*log(2)*(1+X))
    def z(r):
        return h*WIDTH*(1+v*(r-delay-.5*WIDTH))
    law = Moving(kappa=k*.001)
    def rate(r):
        return law.values(120., 1+beta*z(r))[4]/60
    y = rate(R(s))
    f = m*W@(rates/(1+t*rates)**2)+mass@(y/(1+(t-R(s))*y)**2)
    active = m*W@(1/(1+t*rates))+mass@(1/(1+(t-R(s))*y))
    waiting = -h*hi*(1+.5*v*hi)+(m-active+mass.sum())
    # Waiting integrates prehistory up to zero plus all post-zero births.
    return np.array([f, active, waiting, mass.sum(), z(t), rate(t)])


def exclusions():
    tau = .54
    s = pi/OMEGA
    for a in (1/OMEGA, .50):
        try:
            inverse(np.array([s+tau]), tau, a)
        except ValueError:
            pass
        else:
            raise AssertionError("accepted singular release")
    # At the tangent, inverse secant slopes grow as epsilon^(-2/3).
    ratios = []
    for eps in (1.e-5, 1.e-8):
        x = brentq(lambda z: z-sin(OMEGA*z)/OMEGA-eps, 0., .5)
        ratios.append(x/eps)
    assert 99 < ratios[1]/ratios[0] < 101
    # At a=.50, three distinct birth times map to the same release time.
    offset = brentq(lambda z: z-.5*sin(OMEGA*z), .01, 1.)
    roots = s+np.array([-offset, 0., offset])
    assert min(np.diff(roots)) > .4
    assert max(abs(roots+.5*np.sin(OMEGA*roots)-s)) < 1.e-12


def compute():
    exclusions()
    exact = direct(THETA)
    early = np.stack([(direct(THETA+d)-direct(THETA-d))/2.e-4 for d in E], axis=1)
    rows = []
    for n in (300, 600, 1200, 2400):
        t = np.linspace(0, T, n+1)
        inv = inverse(t, *THETA[:2])
        assert max(abs(inv+THETA[0]+THETA[1]*np.sin(OMEGA*inv)-t)) < 2.e-15
        out, g = solve(n=n)
        fd = np.stack([(solve(THETA+d, n, False)[0]-solve(THETA-d, n, False)[0])/2.e-4
                       for d in E], axis=2)
        err = abs(fd-g)
        assert out.min() >= -1.e-14 and np.all(np.isfinite(g))
        rows.append([n, max(abs(out[:, 1]+out[:, 2]-1)), np.max(abs(g[:, 1]+g[:, 2])),
                     np.max(abs(out[n//15]-exact)), np.max(abs(g[n//15]-early)),
                     np.max(err[-1]), np.max(err), *err.max(axis=(0, 1))])
    assert np.all(np.diff(np.asarray(rows)[:, 1:7], axis=0) < 0)
    assert np.all(np.array(rows[-1][1:7]) < [5.e-7, 6.e-6, 1.e-6, 2.e-6, 7.e-6, 3.e-5])
    # Never alter the forward trajectory when removing terms from the tangent.
    ablation = []
    for label in ("full", "limits", "delay", "feedback", "history"):
        alt, grad = (out, g) if label == "full" else solve(n=n, omit=label)
        np.testing.assert_array_equal(alt, out)
        diff = abs(grad-fd)
        ablation.append([label, diff.max(), diff[:, 0].max(), diff[-1, 0].max(),
                         np.max(abs(grad[:, 1]+grad[:, 2]))])
    assert min(r[1] for r in ablation[1:]) > 1.e-2
    return {
        "grid.csv": (["steps", "mass", "d_mass", "early_value", "early_tangent",
                      "final_fd", "all_fd", *PARAMS], rows),
        "drop.csv": (["omitted", "all_fd", "birth_fd", "terminal_birth_fd", "d_mass"], ablation),
    }


def check(write=False):
    for file, (header, rows) in compute().items():
        path = ROOT/file
        if write:
            with path.open("w", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows(
                    [header]+[[r[0], *(f"{x:.10g}" for x in r[1:])] for r in rows])
        with path.open(newline="") as f:
            head, *saved = csv.reader(f)
        assert head == header and [a[0] for a in saved] == [str(r[0]) for r in rows]
        np.testing.assert_allclose(np.array([a[1:] for a in saved], float),
                                   [a[1:] for a in rows], rtol=1.e-5, atol=1.e-10)
    print("Checked seven tangents, six observables, four grids, four omissions and two exclusions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    assert __debug__
    check(parser.parse_args().write)
