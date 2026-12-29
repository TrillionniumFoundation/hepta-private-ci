"""Small deterministic checks of the stochastic lift; no Monte Carlo or fitting."""
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.linalg import expm

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
PINS = {
    'tools/hcsn/hx_renewal_20261229/model.py': '8401fcc3379d07ad098cc1c9d8ee3964285e0df01e9546024c9b262287c7ce49',
    'tools/hcsn/hx_opposed_20261229/model.py': '85124fc421ab388e5e14336a5a4be2d81eeb9759904915334debd692b40c8a99',
}


def source(rel, expected, index):
    path = ROOT / rel
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise RuntimeError('source binding mismatch: ' + rel)
    spec = importlib.util.spec_from_file_location('lift_bound_' + str(index), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


MODELS = [source(p, digest, i) for i, (p, digest) in enumerate(PINS.items())]
RHO, KAPPA = .5, .75


def tilted(h, z=1.):
    return np.array([[-h, RHO], [z * h, -RHO]])


def factorial_generator(h):
    q, j = tilted(h), np.array([[0., 0.], [h, 0.]])
    m = np.zeros((6, 6))
    for k in range(3):
        m[2*k:2*k+2, 2*k:2*k+2] = q
    m[2:4, :2], m[4:6, 2:4] = j, 2*j
    return m


def integrate(fun, t):
    return quad(fun, 0., t, epsabs=2e-13, epsrel=2e-13, limit=100)[0]


def closed_pgf(t, h, a0, z):
    s = h + RHO
    d = math.sqrt((h-RHO)**2 + 4*z*h*RHO)
    k, u = s + 2*h*(z-1)*a0, d*t
    if u < 1e-3:
        phi = -math.expm1(-u)/u if u else 1.
        return math.exp((-s+d)*t/2)*((1+math.exp(-u))/2+k*t*phi/2)
    return ((1+k/d)*math.exp((-s+d)*t/2)
            +(1-k/d)*math.exp((-s-d)*t/2))/2


def main(output):
    if output.exists():
        raise FileExistsError('fresh output required; existing evidence is preserved')
    started = time.perf_counter()
    errors, failures, checked, cases = {}, [], 0, 0

    def check(name, value, reference, atol=4e-11, rtol=2e-10):
        nonlocal checked
        checked += 1
        error = abs(float(value)-float(reference))
        errors[name] = max(errors.get(name, 0.), error)
        if not math.isfinite(error) or error > atol+rtol*abs(float(reference)):
            failures.append(dict(name=name, value=float(value), reference=float(reference)))

    for h in (0., .1, .25, .5, 1.):
        s, eq = h+RHO, RHO/(h+RHO)
        for a0 in (0., .4, 1.):
            init = np.array([a0, 1-a0, 0., 0., 0., 0.])
            for t in (0., 1e-8, .2, 2., 20., 200.):
                cases += 1
                moments = expm(t*factorial_generator(h)) @ init
                ready = lambda u: eq+(a0-eq)*math.exp(-s*u)
                mean = float(moments[2:4].sum())
                check('mean_compensator_integral', mean, integrate(lambda u: h*ready(u), t))
                check('ready_closed_form', moments[0], ready(t))
                no_event = a0*math.exp(-h*t)+(1-a0)*(math.exp(-RHO*t)
                    + integrate(lambda u: RHO*math.exp(-RHO*u-h*(t-u)), t))
                check('zero_event_waiting_integral', (expm(t*tilted(h, 0.))@init[:2]).sum(), no_event)
                for z in (0., .3, .8, 1.):
                    check('pgf_closed_vs_matrix', closed_pgf(t, h, a0, z),
                          (expm(t*tilted(h, z))@init[:2]).sum())
                c, p, b0 = .3, .4*h, .2
                for polarity, model in enumerate(MODELS):
                    old = model.frozen_step((b0, a0), (c, p, h), t)
                    d0 = (3*(c if polarity == 0 else 1-c)+9*p)/16
                    b = math.exp(-KAPPA*t)*b0+KAPPA*integrate(
                        lambda u: math.exp(-KAPPA*(t-u))*(d0+.25*h*ready(u)), t)
                    check('mean_B_' + str(polarity), old['state'][0], b)
                    check('mean_R_' + str(polarity), old['state'][1], moments[0])
                    check('mean_N_' + str(polarity), old['events'], mean)

    stationary = []
    for h in (.1, .25, .5, 1.):
        s, rate, t = h+RHO, h*RHO/(h+RHO), 1000.
        init = np.array([RHO/s, h/s, 0., 0., 0., 0.])
        v = expm(t*factorial_generator(h)) @ init
        mean = float(v[2:4].sum())
        variance = float(v[4:6].sum())+mean-mean*mean
        exact_var = rate*t-2*rate**2*t/s+2*rate**2*(-math.expm1(-s*t))/s**2
        check('stationary_mean', mean, rate*t)
        check('stationary_variance', variance, exact_var, atol=2e-8)
        stationary.append(dict(h=h, time=t, mean=mean, variance=variance,
                               finite_fano=variance/mean, limiting_fano=(h*h+RHO*RHO)/s**2))

    durations, hazards = (.1, .7, 1.5, .2), (.2, .9, .1, .7)
    init = np.array([.4, .6, 0., 0., 0., 0.])
    moments, survival = init.copy(), init[:2].copy()
    states, totals = [np.array([.2, .4]), np.array([.2, .4])], [0., 0.]
    for t, h in zip(durations, hazards):
        moments = expm(t*factorial_generator(h)) @ moments
        r0, i0 = survival
        survival = np.array([r0*math.exp(-h*t)+i0*integrate(
            lambda u: RHO*math.exp(-RHO*u-h*(t-u)), t), i0*math.exp(-RHO*t)])
        for k, model in enumerate(MODELS):
            result = model.frozen_step(states[k], (.3, .4*h, h), t)
            states[k], totals[k] = result['state'], totals[k]+result['events']
            check('piecewise_ready_' + str(k), states[k][1], moments[0])
            check('piecewise_count_' + str(k), totals[k], moments[2:4].sum())
    v = init[:2].copy()
    for t, h in zip(durations, hazards):
        v = expm(t*tilted(h, 0.)) @ v
    check('piecewise_zero_event', v.sum(), survival.sum())
    unchanged = {p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() == d for p, d in PINS.items()}
    if not all(unchanged.values()):
        failures.append(dict(name='source_changed_during_check'))
    result = dict(schema='hepta.stochastic-renewal-lift.qualification.v1', checked=checked,
        passed=checked-len(failures), all_passed=not failures, constant_cases=cases,
        max_absolute_errors=errors, failures=failures, stationary_moments=stationary,
        source_sha256=PINS, source_unchanged=unchanged,
        qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        elapsed_seconds=time.perf_counter()-started,
        pathwise_N_le_T_counterexample=dict(T=.2, h=1., a0=1., probability=1-math.exp(-.2)),
        scope='Deterministic F64 matrix/integral checks, not Monte Carlo or an interval proof; exogenous fixed inputs; no nonlinear-readout closure or sampled-path gradient claim.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: result[k] for k in ('checked', 'passed', 'all_passed', 'elapsed_seconds')}))
    return 0 if not failures else 1


if __name__ == '__main__':
    raise SystemExit(main(Path(sys.argv[1])))
