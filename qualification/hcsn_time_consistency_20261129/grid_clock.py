"""Quantify repeated spatial projection at fixed physical time.

The first-passage subproblem and reset interpolation have the geometry of
PopulationCell at Git commit 896a2432ce7170cdd6ee2c39be4b830d3f83ae61.
Rows are absorbing Markov chains. No post-hit reinjection is appropriate
for a first-hit observable. No PyTorch or original training data is needed.
"""
import argparse
import hashlib
import json
import math
import os
import platform
import sys
from pathlib import Path

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.special import log_ndtr, ndtr
from threadpoolctl import threadpool_info, threadpool_limits


SIGMA = 0.23
HORIZON = 1.0
RESET = 0.30
COUNTS = (1, 4, 16, 64, 256, 1024, 4096, 16384)
DRIFTS = (-0.10, 0.0, 0.10)


def phi(z):
    return np.exp(-0.5 * z**2) / math.sqrt(2 * math.pi)


def hit_and_gradient(x, drift, time):
    """Half-line Brownian hitting CDF and its exact physical-drift derivative."""
    width = SIGMA * math.sqrt(time)
    direct = (-x - drift * time) / width
    mirror = (-x + drift * time) / width
    image = np.exp(-2 * drift * x / SIGMA**2 + log_ndtr(mirror))
    return ndtr(direct) + image, -2 * x * image / SIGMA**2


def bin_mass_log_and_derivative(means, cuts, dt):
    width = SIGMA * math.sqrt(dt)
    lower = (np.r_[0., cuts][None, :] - means[:, None]) / width
    upper = (np.r_[cuts, np.inf][None, :] - means[:, None]) / width
    right_tail = lower > 0
    near = log_ndtr(np.where(right_tail, -lower, upper))
    far = log_ndtr(np.where(right_tail, -upper, lower))
    with np.errstate(divide='ignore'):
        log_mass = near + np.log(-np.expm1(far - near))
    derivative = (dt / width) * (phi(lower) - phi(upper))
    return log_mass, derivative


def projected_kernel(grid, drift, dt):
    """Independent FP64 evaluation of the reference interval law and its JVP."""
    cuts = (grid[:-1] + grid[1:]) / 2
    normal, dn = bin_mass_log_and_derivative(grid + drift * dt, cuts, dt)
    reflected, dr = bin_mass_log_and_derivative(-grid + drift * dt, cuts, dt)
    log_tilt = -2 * drift * grid[:, None] / SIGMA**2
    ratio = np.minimum(0., reflected + log_tilt - normal)
    survived = np.exp(normal) * (-np.expm1(ratio))
    image = np.exp(reflected + log_tilt)
    ds = dn - np.exp(log_tilt) * dr + 2 * grid[:, None] * image / SIGMA**2
    hit, dh = hit_and_gradient(grid, drift, dt)
    size = len(grid) + 1
    p = np.zeros((size, size))
    d = np.zeros_like(p)
    p[:-1, :-1], p[:-1, -1], p[-1, -1] = survived, hit, 1.
    d[:-1, :-1], d[:-1, -1] = ds, dh
    return p, d


def initial(grid):
    hi = int(np.searchsorted(grid, RESET))
    assert 0 < hi < len(grid)
    weights = np.zeros(len(grid) + 1)
    weights[hi] = (RESET - grid[hi-1]) / (grid[hi] - grid[hi-1])
    weights[hi-1] = 1 - weights[hi]
    return weights


def propagated_first_hit(grid, drift, substeps):
    """Differentiate actual propagation by the product rule, with binary powers."""
    p, d = projected_kernel(grid, drift, HORIZON / substeps)
    v = initial(grid)
    dv = np.zeros_like(v)
    count = substeps
    while count:
        if count & 1:
            v, dv = v @ p, dv @ p + v @ d
        count //= 2
        if count:
            p, d = p @ p, d @ p + p @ d
    return float(v[-1]), float(dv[-1]), float(abs(v.sum() - 1.))


def independent_density_gradient(x, drift, y, dt):
    width = SIGMA * math.sqrt(dt)
    z = (y - x - drift * dt) / width
    density = phi(z) / width * (-np.expm1(-2 * x * y / width**2))
    return density, density * (y - x - drift * dt) / SIGMA**2


def independent_checks(grid):
    max_quad, max_jvp, max_rowsum = 0., 0., 0.
    cuts = np.r_[0., (grid[:-1] + grid[1:]) / 2, np.inf]
    for mu in DRIFTS:
        for dt in (0.25, 1.):
            p, d = projected_kernel(grid, mu, dt)
            max_rowsum = max(max_rowsum, np.abs(p.sum(1)-1).max(), np.abs(d.sum(1)).max())
            for i in (0, 2, 7):
                for j in (0, 2, 7, len(grid)-1):
                    a, b = cuts[j:j+2]
                    for n, source in enumerate((p, d)):
                        val = quad(lambda y: independent_density_gradient(grid[i], mu, y, dt)[n],
                                   a, b, epsabs=1e-13, epsrel=1e-12)[0]
                        max_quad = max(max_quad, abs(source[i, j] - val))
        for n in (1, 16, 256):
            eps = 3e-5
            f = lambda u: propagated_first_hit(grid, u, n)[0]
            fd = (f(mu-2*eps)-8*f(mu-eps)+8*f(mu+eps)-f(mu+2*eps))/(12*eps)
            max_jvp = max(max_jvp, abs(fd - propagated_first_hit(grid, mu, n)[1]))
    assert max_quad < 2e-12 and max_jvp < 1e-7 and max_rowsum < 1e-12
    return {'density_and_density_gradient_max_abs_error': float(max_quad),
            'fourth_order_difference_max_abs_error': float(max_jvp),
            'one_step_rowsum_and_derivative_max_abs_error': float(max_rowsum)}


def effective_coefficients(c):
    """Infinite, regular interior grid; all neglected Gaussian tails are <1e-100."""
    k = np.arange(-math.ceil(24/c)-2, math.ceil(24/c)+3)
    low, high = c*(k-0.5), c*(k+0.5)
    right = low > 0
    prob = np.where(right, ndtr(-low)-ndtr(-high), ndtr(high)-ndtr(low))
    return {'c':c, 'drift_multiplier':float(c * phi(high).sum()),
            'variance_multiplier':float(c**2 * np.sum(k*k*prob))}


def run():
    default = np.linspace(0.015, 1.30, 12)
    checks = independent_checks(default)
    rows = []
    for mu in DRIFTS:
        for k in (12, 24, 48):
            grid = np.linspace(0.015, 1.30, k)
            exact, de = hit_and_gradient(grid, mu, HORIZON)
            w = initial(grid)[:-1]
            for n in COUNTS:
                h, dh, lost = propagated_first_hit(grid, mu, n)
                rows.append({'grid_atoms':k, 'drift':mu, 'substeps':n, 'hit':h, 'd_hit_d_drift':dh,
                             'exact_hit':float(w@exact), 'exact_d_hit_d_drift':float(w@de),
                             'mass_residual':lost})
    coefs = [effective_coefficients(c) for c in (0.25, 0.5, 1., 2., 4., 8., 12.)]
    fixed = [r for r in rows if r['grid_atoms']==12]
    assert max(abs(r['hit']-r['exact_hit']) for r in fixed if r['substeps']==1) < 1e-12
    assert max(abs(r['hit']) for r in fixed if r['substeps']==16384) < 1e-50
    assert max(abs(r['d_hit_d_drift']) for r in fixed if r['substeps']==16384) < 1e-50
    return {'model':{'sigma':SIGMA, 'horizon':HORIZON, 'reset':RESET,
                     'grid_first':.015, 'grid_last':1.30, 'cohort':'analytic law, no training data'},
            'source':{'reference_commit':'896a2432ce7170cdd6ee2c39be4b830d3f83ae61',
                      'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()},
            'environment':{'python':sys.version.split()[0], 'numpy':np.__version__, 'scipy':scipy.__version__,
                           'arch':platform.machine(), 'blas':[{k:p.get(k) for k in ('internal_api','num_threads','version','architecture')} for p in threadpool_info()]},
            'checks':checks, 'rows':rows, 'infinite_interior_coefficients':coefs}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        results = run()
    with args.output.open('x') as stream:
        json.dump(results, stream, indent=2, allow_nan=False)
        stream.write('\n')
