"""Validate B11 counterexamples and the finite-horizon streaming remedy."""
import argparse
import csv
from fractions import Fraction as Q
from math import comb
from pathlib import Path

import mpmath as mp
import numpy as np

from refractory.closure import (N, T, C, M, H, V, AMP, TAU, OMEGA, LIMIT,
                                Moments, bounds, trajectory)
from refractory.renew import inverse, solve

DIR = Path(__file__).resolve().parent
RANKS = (24, 48, 72, 96, 128, 160, 192, 208)


def product(coeffs, shifts):
    """Multiply in ascending powers by each (1+x+shift)."""
    v = list(map(Q, coeffs))
    for s in shifts:
        v = [(1+s)*a+b for a, b in zip(v+[0], [0]+v, strict=True)]
    return v


def counterexample(m, samples):
    # Difference of two strictly positive initial densities.
    n = m+len(samples)+2
    leg = [(-1)**(n-k)*comb(n, k)*comb(n+k, k) for k in range(n+1)]
    factor = product([1], [0, *samples])
    G = sum(factor)
    p = [x/G for x in product(leg, [0, *samples])]
    integral = lambda poly, j=0: sum(x/(i+j+1) for i, x in enumerate(poly))
    assert all(integral(p, j) == 0 for j in range(m+1))
    assert integral(product(leg, samples)) == 0  # Equal initial birth rate.
    for i, _ in enumerate(samples):
        rest = samples[:i]+samples[i+1:]
        assert integral(product(leg, [0, 0, *rest])) == 0

    # Independent 90-digit integral recurrence and signed Rodrigues formula.
    number = lambda x: mp.mpf(x.numerator)/x.denominator
    z = mp.mpf(1)/8
    v = mp.log1p(1/(1+z))
    diff = mp.mpf(0)
    for i, a in enumerate(product(p, [0])):
        if i:
            v = mp.mpf(1)/i-(1+z)*v
        diff += number(a)*v
    integral_mp = mp.quad(lambda x: (x*(1-x))**n/(1+x+z)**(n+1), [0, 1])
    expected = (-1)**n*z*z*mp.fprod([number(s)-z for s in samples])*integral_mp/number(G)
    assert abs(diff/expected-1) < mp.mpf("1e-38")
    return m, len(samples), n, float(diff)


def precise_reference(out):
    """80+ digit direct sums given the uncompressed discrete release stream."""
    times = np.linspace(0., T, N+1)
    u = inverse(times, TAU, AMP)
    pre = np.where(u < 0, H*(1+V*u), np.interp(u, times, out[:, 0]))
    j = pre/(1+AMP*OMEGA*np.cos(OMEGA*u))
    data = list(zip(map(mp.mpf, times), map(mp.mpf, j), map(mp.mpf, out[:, 5]), strict=True))
    ref = {}
    for i in (1, 8, 40, 80, 150, 300, 620, 900, N):
        t = data[i][0]
        z = C*t
        l = mp.log1p(1/(1+z))
        A = M*(1-z*l)
        F = mp.mpf(M)*C*(l-z/((1+z)*(2+z)))
        for k, (r, flow, y) in enumerate(data[:i+1]):
            S = 1/(1+y*(t-r))
            w = flow*T/N*(.5 if k in (0, i) else 1)
            A += w*S
            F += w*y*S*S
        ref[i] = F, A
    return ref


def run():
    with mp.workdps(90):
        examples = [counterexample(m, []) for m in (0, 2, 4, 8, 12, 20)]
        examples.append(counterexample(4, [Q(i, 20) for i in range(1, 5)]))
        out = solve(n=N, tangent=False)[0]
        ref = precise_reference(out)
        rows = []
        for p in RANKS:
            eA, eF, bF, bA = bounds(p)
            atom = Moments(p)
            atom.add(0., LIMIT, 1.)
            a, f = atom.read(0.)
            assert abs(1-a-float(eA)) < 2.e-15
            assert abs(1-f/LIMIT-float(eF)) < 2.e-15
            replay = trajectory(p, frozen=out)
            err = [float(max(abs(replay[i, k]-ref[i][k]) for i in ref)) for k in (0, 1)]
            loop = trajectory(p)
            diff = abs(loop-out).max(axis=0)
            assert err[0] <= 2*float(eF)+5.e-14 and err[1] <= float(eA)+5.e-14
            assert np.all(np.isfinite(loop)) and np.min(loop) > -1.e-13
            if p >= 96:
                assert max(diff) < 5.e-11
            rows.append([p, eA, eF, bF, bA, *err, diff[0], diff[1], diff[5], max(diff)])
        assert bounds(192)[2] < Q("1.21e-9") and bounds(192)[3] < Q("1.4e-8")
        assert bounds(208)[2] < Q("1.11e-10") and bounds(208)[3] < Q("1.28e-9")
    return {
        "counterexample.csv": ("max_moment extra_survivals legendre_degree signed_gap", examples),
        "compression.csv": ("degree relative_survival_bound relative_birth_bound "
                            "closed_birth_bound closed_active_bound replay_birth_mp replay_active_mp "
                            "loop_birth loop_active loop_rate loop_all", rows),
    }


def check(write=False):
    for filename, (names, rows) in run().items():
        file = DIR/filename
        if write:
            with file.open("w", newline="") as stream:
                writer = csv.writer(stream, lineterminator="\n")
                writer.writerow(names.split())
                for row in rows:
                    writer.writerow(["" if a is None else f"{float(a):.12g}" for a in row])
        with file.open(newline="") as stream:
            header, *saved = csv.reader(stream)
        assert header == names.split()
        for actual, expected in zip(saved, rows, strict=True):
            for a, b in zip(actual, expected, strict=True):
                if b is None:
                    assert not a
                else:
                    tol = 5.e-14 if filename == "compression.csv" else 0.
                    assert abs(float(a)-float(b)) <= tol+abs(float(b))*1.e-7
    print("Verified 7 density pairs and 8 streaming degrees on the B07 population.")


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    check(parser.parse_args().write)
