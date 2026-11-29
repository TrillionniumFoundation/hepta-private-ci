"""Time-consistent control for the HCSN first-hit subproblem.

The Q rates and midpoint geometry reproduce
hepta-private-ci@23b96089518a3f0ceca5678d86e4944559b07b32
proposals/hcsn_semigroup_v1/semigroup_candidate.py.
This control adds finite-time drift sensitivities and a moving-wall
slope reversal checked against independent continuum quadrature.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad_vec
from scipy.linalg import expm, expm_frechet
from threadpoolctl import threadpool_limits

from grid_clock import (DRIFTS, SIGMA, hit_and_gradient, initial,
                        independent_density_gradient, projected_kernel)

SOURCE_GRID = np.linspace(.015, 1.30, 12)
SOURCE_WEIGHTS = initial(SOURCE_GRID)[:-1]
ENDPOINT = 1.30


def bernoulli_and_grad(z):
    if abs(z) < .01:
        return (1 - z/2 + z*z/12 - z**4/720 + z**6/30240,
                -.5 + z/6 - z**3/180 + z**5/5040)
    denominator = math.expm1(z)
    return z/denominator, (denominator - z*math.exp(z)) / denominator**2


def fv_generator(k, mu):
    h = ENDPOINT / k
    diffusion = SIGMA**2 / 2
    pe_grad = h / diffusion
    pe = mu * pe_grad
    q, d = np.zeros((2, k+1, k+1))
    def rates(factor, sign):
        val, der = bernoulli_and_grad(sign*pe)
        return factor*val, factor*sign*pe_grad*der
    up = rates(diffusion/h**2, -1.)
    down = rates(diffusion/h**2, 1.)
    kill = rates(2*diffusion/h**2, .5)
    for i in range(k):
        if i < k-1:
            q[i, i+1], d[i, i+1] = up
        j = i-1 if i else k
        q[i, j], d[i, j] = down if i else kill
    np.fill_diagonal(q, -q.sum(axis=1))
    np.fill_diagonal(d, -d.sum(axis=1))
    return q, d


def source_weights_on_fv(k):
    centers = (np.arange(k)+.5) * ENDPOINT / k
    v = np.zeros(k+1)
    for x, p in zip(SOURCE_GRID, SOURCE_WEIGHTS):
        if p == 0:
            continue
        hi = np.searchsorted(centers, x)
        assert 0 < hi < k
        upper = (x - centers[hi-1]) / (centers[hi] - centers[hi-1])
        v[hi-1] += (1-upper)*p
        v[hi] += upper*p
    return v


def powers(p, d, n):
    v, dv = np.eye(len(p)), np.zeros_like(d)
    while n:
        if n & 1:
            v, dv = v @ p, dv @ p + v @ d
        n //= 2
        if n:
            p, d = p @ p, d @ p + p @ d
    return v, dv


def segment(method, k, mu, time, steps):
    if method == 'finite_volume':
        q, derivative = fv_generator(k, mu)
        p, d = expm_frechet(q * (time/steps), derivative * (time/steps))
    else:
        assert k == 12
        p, d = projected_kernel(SOURCE_GRID, mu, time / steps)
    return powers(p, d, steps)


def numerical(method, k, mus, times, refinements):
    weights = source_weights_on_fv(k) if method == 'finite_volume' else np.r_[SOURCE_WEIGHTS, 0.]
    derivatives = []
    for mu, time, steps in zip(mus, times, refinements, strict=True):
        p, d = segment(method, k, mu, time, steps)
        derivatives = [g @ p for g in derivatives] + [weights @ d]
        weights = weights @ p
    return float(weights[-1]), [float(g[-1]) for g in derivatives], float(abs(weights.sum()-1)), float(weights.min())


def oracle(mus, times):
    if len(mus) == 1:
        values, gradients = hit_and_gradient(SOURCE_GRID, mus[0], times[0])
        return float(SOURCE_WEIGHTS @ values), [float(SOURCE_WEIGHTS @ gradients)], 0.
    mu1, mu2 = mus
    t1, t2 = times
    result, error = np.zeros(3), 0.
    for x, weight in zip(SOURCE_GRID, SOURCE_WEIGHTS):
        if weight == 0:
            continue
        hit, dh = hit_and_gradient(x, mu1, t1)
        def integrand(y):
            p, dp = independent_density_gradient(x, mu1, y, t1)
            f, df = hit_and_gradient(y, mu2, t2)
            return np.array([p*f, dp*f, p*df])
        integral, estimate = quad_vec(integrand, 0, np.inf, epsabs=1e-12, epsrel=1e-12)
        result += weight * (np.array([hit, dh, 0.]) + integral)
        error += weight * estimate
    return float(result[0]), result[1:].tolist(), float(error)


def main(output):
    protocols = [{'id':f'constant_{mu:+.2f}', 'mus':[mu], 'times':[1.]} for mu in DRIFTS]
    protocols.append({'id':'slope_reversal','mus':[.2,-.28], 'times':[.4,.6]})
    rows, checks = [], {}
    for protocol in protocols:
        mus, times = protocol['mus'], protocol['times']
        ref, grad, err = oracle(mus, times)
        for method, sizes in [('projected', (12,)), ('finite_volume', (12, 24, 48, 96))]:
            for k in sizes:
                for n in (1, 64, 1024):
                    split = [n] * len(mus)
                    val, ds, residual, minimum = numerical(method, k, mus, times, split)
                    rows.append({'profile':protocol['id'], 'method':method, 'active_atoms':k,
                                 'substeps_per_segment':n, 'hit':val,'d_hit_d_segment_drift':ds,
                                 'continuum_hit':ref,'continuum_grad':grad,'quadrature_error_estimate':err,
                                 'absolute_hit_error':abs(val-ref),'max_abs_gradient_error':float(max(abs(a-b) for a,b in zip(ds,grad))),
                                 'mass_residual':residual, 'min_terminal_probability':minimum})
    # Independent direct finite differences of the rates and of an expm-only
    # two-segment deployment. No Frechet derivative is used for the differences.
    k = 24
    w = source_weights_on_fv(k)
    mu = np.array(protocols[-1]['mus'])
    times = np.array(protocols[-1]['times'])
    def value(params):
        v = w
        for m,t in zip(params, times):
            v = v @ expm(fv_generator(k,m)[0]*t)
        return float(v[-1])
    eps = 3e-5
    deltas = eps*np.eye(2)
    finite = [(value(mu-2*d)-8*value(mu-d)+8*value(mu+d)-value(mu+2*d))/(12*eps) for d in deltas]
    _, analytic, _, _ = numerical('finite_volume',k,mu,times,[1,1])
    checks['max_abs_independent_fd_gradient_error'] = float(np.abs(np.array(finite)-analytic).max())
    fv = [r for r in rows if r['method']=='finite_volume']
    checks['max_abs_fv_partition_hit_change'] = max(abs(r['hit']-s['hit']) for r in fv for s in fv
        if (r['active_atoms'],r['profile'])==(s['active_atoms'],s['profile']))
    checks['max_abs_fv_partition_gradient_change'] = max(np.max(np.abs(np.array(r['d_hit_d_segment_drift'])-s['d_hit_d_segment_drift'])) for r in fv for s in fv
        if (r['active_atoms'],r['profile'])==(s['active_atoms'],s['profile']))
    checks['max_mass_residual_fv'] = max(r['mass_residual'] for r in fv)
    checks['min_terminal_probability_fv'] = min(r['min_terminal_probability'] for r in fv)
    assert max(checks[key] for key in checks if key.startswith('max')) < 1e-8
    assert checks['min_terminal_probability_fv'] >= -1e-13
    with output.open('x') as out:
        json.dump({'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   'grid_script_sha256':hashlib.sha256(Path(__file__).with_name('grid_clock.py').read_bytes()).hexdigest(),
                   'control_commit':'23b96089518a3f0ceca5678d86e4944559b07b32','fv_endpoint':ENDPOINT,
                   'source_atoms':SOURCE_GRID[SOURCE_WEIGHTS>0].tolist(),
                   'source_weights':SOURCE_WEIGHTS[SOURCE_WEIGHTS>0].tolist(),
                   'protocols':protocols, 'checks':checks, 'rows':rows}, out, indent=2, allow_nan=False)
        out.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    with threadpool_limits(limits=1):
        main(parser.parse_args().output)
