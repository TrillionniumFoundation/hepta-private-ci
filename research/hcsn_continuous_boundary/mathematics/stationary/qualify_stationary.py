"""Independent Green-density integration, interval signs and tail sizing."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time

import mpmath
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

from stationary import Contract, moments, stationary_derivative, occupation_density, equilibrium_bias, escape_probability_bound, minimum_corridor_length


def quadrature(boundary, c):
    gap, k = c.reset-boundary, c.kappa
    delta = np.exp(-c.discount*c.delay)
    missing = -np.expm1(-c.discount*c.delay)
    hit = np.exp(-k*gap)
    amplitude = missing/(1-delta*(2*hit-hit*hit))
    intervention = c.reward/c.discount*(boundary+.5*c.sigma**2*k/c.discount)

    def call(y):
        return c.reward/(c.discount*k)*(k*y+np.expm1(-k*y))

    def risk(y):
        h = np.exp(-k*y)
        return amplitude*(2*h-h*h)

    def integral(fn):
        return (quad(lambda y: occupation_density(y, boundary, c)*fn(y), 0, gap, epsabs=1e-12)[0]
                +quad(lambda y: occupation_density(y, boundary, c)*fn(y), gap, np.inf, epsabs=1e-12)[0])

    duration = integral(lambda y: 1.)
    age_call = quad(lambda s: (np.exp(-c.discount*s)*(intervention+call(gap))-intervention)/c.call_scale,
                    0, c.delay, epsabs=1e-12)[0]
    age_risk = quad(lambda s: np.exp(-c.discount*s)*risk(gap), 0, c.delay, epsabs=1e-12)[0]
    values = np.array([(integral(call)/c.call_scale+age_call)/(duration+c.delay),
                       (integral(risk)+age_risk)/(duration+c.delay)])
    return values, duration


def interval_signs():
    """Outward interval arithmetic for three disjoint equilibrium brackets."""
    iv = mpmath.iv
    iv.dps = 50
    n = iv.mpf
    v, D, r, q, a, tau = n('0.5'), n('0.03125'), n('0.5'), n('1'), n('0.2'), n('0.1')
    k = 2*r/(iv.sqrt(v*v+4*D*r)+v)
    delta = iv.exp(-r*tau); missing = 1-delta
    scale = q/(r*k)*(k*2+iv.exp(-k*2)-1)
    records = []
    for value in ('-0.40', '-0.30', '-0.25', '-0.12', '-0.10', '-0.055'):
        b = n(value); g = a-b; hit = iv.exp(-k*g); psi = 2*hit-hit*hit
        amp = missing/(1-delta*psi)
        duration = g/v
        e1 = (1-iv.exp(-k*g))/(D*k*k+v*k)
        e2 = (1-iv.exp(-2*k*g))/(4*D*k*k+2*v*k)
        Iy = g*g/(2*v)+D*g/v**2
        I = q/r*(b+D*k/r)
        Cg = q/(r*k)*(k*g+iv.exp(-k*g)-1)
        cm = (q/(r*k)*(k*Iy+e1-duration)+(I+Cg)*missing/r-I*tau)/(scale*(duration+tau))
        rm = amp*(2*e1-e2+psi*missing/r)/(duration+tau)
        u = (b+n('.45'))/n('.4')
        value_interval = iv.log(u/(1-u))+n('.7')*cm-n('14.5')*rm+n('4.185')
        sign = -1 if value_interval.b < 0 else 1 if value_interval.a > 0 else 0
        records.append(dict(boundary=value, sign=sign, enclosure=str(value_interval)))
    assert [r['sign'] for r in records] == [-1, 1, 1, -1, -1, 1]
    return records


def main():
    started = time.perf_counter()
    cases = []
    for c in (Contract(), Contract(drift=-.2, sigma=.4, discount=.3, reward=.8, reset=.4, delay=.25)):
        for b in np.linspace(c.boundary_low+.01, c.boundary_high-.01, 7):
            values, duration = quadrature(b, c)
            analytic = moments(b, c)
            derivative = stationary_derivative(b, c)
            fd = (moments(b+1e-5, c)-moments(b-1e-5, c))/(2e-5)
            cases.append(dict(contract=asdict(c), boundary=float(b), analytic=analytic.tolist(),
                              independent_quadrature=values.tolist(), max_error=float(np.max(abs(values-analytic))),
                              mean_cycle_error=abs(duration-(c.reset-b)/(-c.drift)),
                              derivative_error=float(np.max(abs(fd-derivative)))))
    c = Contract()
    residual = lambda b: equilibrium_bias(b, .7, 14.5, contract=c)+4.185
    roots = [brentq(residual, lo, hi, xtol=1e-14) for lo, hi in ((-.4,-.3),(-.25,-.12),(-.1,-.055))]
    derivative_bias = lambda b: 1/((b-c.boundary_low)*(c.boundary_high-b)/(c.boundary_high-c.boundary_low))+.7*stationary_derivative(b)[0]-14.5*stationary_derivative(b)[1]
    folds = [brentq(derivative_bias, lo, hi) for lo, hi in ((-.35,-.2),(-.15,-.07))]
    tail = []
    for horizon in (1., 1000., 12500., 1.e6):
        length = minimum_corridor_length(horizon, 1e-6, c)
        tail.append(dict(horizon=horizon, fixed_length_2=escape_probability_bound(horizon, 2., c),
                         length_for_probability_1e_6=length,
                         check=escape_probability_bound(horizon, length, c)))
    result = dict(scope="Natural half-line stationary law; exact stationary full-law equilibria. Static branches do not determine delayed dynamic stability. Tail bound applies separately to the continuous absorbing corridor with point resets, not automatically to the FV/B3 numerical chain.",
                  quadrature_cases=cases, interval_equilibrium_brackets=interval_signs(),
                  example=dict(call_gain=.7, risk_gain=14.5, self_link=0., bias=-4.185,
                               equilibrium_boundaries=roots,
                               equilibrium_rates=[1/(c.delay+(c.reset-b)/(-c.drift)) for b in roots],
                               equilibrium_residuals=[float(residual(b)) for b in roots],
                               static_fold_boundaries=folds,
                               static_fold_biases=[float(equilibrium_bias(b,.7,14.5)) for b in folds]),
                  tail_bound=tail, elapsed_seconds=time.perf_counter()-started)
    assert max(r['max_error'] for r in cases) < 1e-10
    assert max(r['derivative_error'] for r in cases) < 1e-7
    root = Path(__file__).parent
    result['source_sha256'] = {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/'stationary.py', Path(__file__))}
    (root/'RESULTS.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(cases=len(cases), maximum_quadrature_error=max(r['max_error'] for r in cases),
                         maximum_derivative_error=max(r['derivative_error'] for r in cases),
                         example=result['example'], tail=tail), indent=2))


if __name__ == '__main__':
    main()
