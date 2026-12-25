"""A finite-volume repair for first-passage gates with exogenous drift.

The reset atom is kept apart. Each occupied survivor bin is represented by
its conditional mean. No learned parameters, labels or network outputs here.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import ndtr, log_ndtr

import renewal


DT, SIGMA, B = .5, .7, 1.
COUNTS = (0, 1, 8, 32, 64)


def project(values, weights, drift, cells, dt=DT, sig=SIGMA, boundary=B):
    """Perform one exact absorbing transition, then compress its output law."""
    s = sig*math.sqrt(dt)
    d = boundary-values[:, None]
    m = values[:, None]+drift*dt
    if cells > 1:
        edges = np.linspace(boundary-8*sig, boundary, cells)[None, :]
    else:
        edges = np.array([[boundary]])
    z = (edges-m)/s
    r = z-2*d/s
    log_weight = 2*drift*d/(sig*sig)
    image = np.exp(log_weight+log_ndtr(r))
    diff = ndtr(z)-image
    phidiff = (np.exp(-.5*z*z)-np.exp(log_weight-.5*r*r))/math.sqrt(2*math.pi)
    first = m*diff-2*d*image-s*phidiff
    H, J = weights @ diff, weights @ first
    event = 1-H[-1]
    if event < -1e-12 or event > 1+1e-12:
        raise ArithmeticError('invalid reset mass')
    event = np.clip(event, 0., 1.)
    m2 = (m[:, 0]**2+s*s)*diff[:, -1] - 4*d[:, 0]*(m[:, 0]+d[:, 0])*image[:, -1]
    m2 += (2*d[:, 0]*s/math.sqrt(2*math.pi))*np.exp(-.5*z[:, -1]**2)
    second = weights @ m2
    if cells == 0:  # match the original single-state approximation
        return np.array([J[-1]]), np.ones(1), event, max(second-J[-1]**2, 0.)
    masses = np.diff(H, prepend=0.)
    moments = np.diff(J, prepend=0.)
    occupied = masses > 1e-14
    w = np.append(masses[occupied], event)
    v = np.append(moments[occupied]/masses[occupied], 0.)
    if abs(w.sum()-1.) > 1e-11 or abs(w @ v-J[-1]) > 1e-10 or max(v) > boundary+1e-9:
        raise ArithmeticError('non-conservative projection')
    return v, w, event, max(second - w @ (v*v), 0.)


def run_schedule(drifts, cells):
    v, w, rows = np.zeros(1), np.ones(1), []
    for mu in drifts:
        v, w, p, residual = project(v, w, mu, cells)
        rows.append([p, w @ v, residual])
    return np.array(rows)


def multi_step_bound(exact_events, residual, mu=.35, dt=DT, sig=SIGMA):
    """Projection bias bound for constant drift, excluding floating error."""
    n = len(exact_events)
    lag = np.arange(1, n+1)
    kappa = 2*mu/sig**2
    s = sig*np.sqrt(dt*lag)
    # Curvature estimates for the cumulative probability from arbitrary state.
    curvature = 2/(s*s*np.sqrt(2*np.pi*np.e)) + kappa**2 + abs(kappa)/(s*np.sqrt(2*np.pi))
    # q_0 = 1, so event starting at x is sum_j (F_j(x)-F_{j-1}(x)) q_{k-j}.
    coeffs = np.abs(np.diff(np.r_[0., 1., exact_events]))
    event_curvature = np.convolve(curvature, coeffs)[:n]
    return np.r_[0., .5*np.convolve(residual, event_curvature)[:n-1]]


def constant():
    n, mu = 24, .35
    exact, approx = renewal.solve(n, DT, mu, SIGMA, B)
    rows = {}
    for k in COUNTS:
        solved = run_schedule(np.full(n, mu), k)
        err = np.abs(solved[:, 0]-exact[:, 0])
        bound = multi_step_bound(exact[:, 0], solved[:, 2])
        assert np.all(err <= bound+1e-10)
        if k == 0:
            np.testing.assert_allclose(solved[:, :2], approx, atol=1e-11)
        rows[k] = dict(expected_events=float(solved[:, 0].sum()),
                       maximum_error=float(err.max()), maximum_bound=float(bound.max()),
                       final_bound=float(bound[-1]), second_event=float(solved[1, 0]))
    return rows


def sample(drifts, rng, count):
    v, hits = np.zeros(count), []
    for mu in drifts:
        x = v + mu*DT + SIGMA*math.sqrt(DT)*rng.normal(size=count)
        p = np.exp(-2*(B-v)*np.maximum(0., B-x)/(SIGMA**2*DT))
        event = rng.random(count) < p
        v = np.where(event, 0., x)
        hits.append(event.mean())
    return np.array(hits)


def evaluate(wheel):
    import experiment as e
    (x, _, _, _), split = e.prepare(wheel, False)
    # Real pulse schedules from 40 disjoint training recordings only.
    seed, count = 15299, 100000
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(x))[:40]
    drifts = .35+.7*np.tanh(x.numpy()[idx, :, 0].astype(float)).reshape(10, 24)
    ref = np.array([sample(seq, rng, count) for seq in drifts])
    radius = math.sqrt(math.log(2*ref.size/.001)/(2*count))
    results = {}
    for k in COUNTS:
        p = np.array([run_schedule(seq, k)[:, 0] for seq in drifts])
        results[k] = dict(mae=float(abs(p-ref).mean()), max_error=float(abs(p-ref).max()),
                           event_probabilities=p.tolist())
    return dict(seed=seed, simulation_count=count, simultaneous_radius=radius,
                source_rows=np.array(split['fit'])[idx].reshape(10, 4).tolist(),
                constant=constant(), drifts=drifts.tolist(), bridge=ref.tolist(),
                projected=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('wheel', type=Path)
    answer = evaluate(parser.parse_args().wheel)
    print(answer['constant'])
    print(answer['simultaneous_radius'])
    for k, row in answer['projected'].items():
        print(k, row['mae'], row['max_error'])
    Path(__file__).with_name('projection.json').write_text(json.dumps(answer, separators=(',', ':'))+'\n')
