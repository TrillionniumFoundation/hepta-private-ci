"""Replay potential-preserving projection with separate Python erfc kernels."""
import argparse
import json
from math import ceil, exp, fsum, log, pi, sqrt
from pathlib import Path

from route_quant import (STEP, RESET, WAIT, SIGMA, START, cdf, hit, forecast,
                         project, require, same)

HERE = Path(__file__).resolve().parent


def potential(state, mu):
    a, r = state
    k = 2*mu/SIGMA**2
    q = exp(-k*RESET)
    return (fsum(w*exp(-k*x) for x, w in a)+q*fsum(w for _, w in r))/(1.-q)


def normal_pdf(z):
    return exp(-.5*z*z)/sqrt(2*pi)


def evolve(state, mu, n, mode):
    active, old = state
    cells = [(x, STEP, w) for x, w in active]
    a_atoms, r_atoms = [], []
    for age, w in old:
        rem = WAIT-age
        if rem > STEP:
            r_atoms.append((age+STEP, w))
        elif rem == STEP:
            a_atoms.append((RESET, w))
        else:
            cells.append((RESET, STEP-rem, w))
    flows = [(x, t, w, hit(x, t, mu)) for x, t, w in cells]
    gain = fsum(w*f for _, _, w, f in flows)
    atom = fsum(w for _, w in a_atoms)
    ma = atom+fsum(w*(1-f) for _, _, w, f in flows)
    mr = fsum(w for _, w in r_atoms)+gain
    k = 2*mu/SIGMA**2
    terms = [(x+mu*t, mu*t-x, SIGMA*sqrt(t), exp(-k*x), w, 1-p)
             for x, t, w, p in flows]

    def alive(y):
        return fsum(w*(survival-cdf((m-y)/d)+c*cdf((b-y)/d))
                    for m, b, d, c, w, survival in terms)

    def ages(age):
        if age >= STEP:
            return gain
        return fsum(w*(p-hit(x, t-age, mu)) for x, t, w, p in flows)

    def truncated(y):
        if mode == 'P':
            return fsum(w*(c*(cdf(-b/d)-cdf((-b-y)/d))-(cdf(-m/d)-cdf((-m-y)/d)))
                        for m, b, d, c, w, _ in terms)

        def primitive(b, d):
            return (b*(cdf(b/d)-cdf((b-y)/d)) +
                    d*(normal_pdf(-b/d)-normal_pdf((y-b)/d)))
        return fsum(w*(primitive(m, d)-c*primitive(b, d)) for m, b, d, c, w, _ in terms)

    def quantile_integral(p):
        if atom and before < p <= before+atom:
            return truncated(RESET)+(p-before)*reset
        if p == ma:
            return truncated(float('inf'))+atom*reset
        lo, hi = 0., 128.
        for _ in range(51):
            mid = (lo+hi)/2.
            if alive(mid)+(atom if mid >= RESET else 0.) < p:
                lo = mid
            else:
                hi = mid
        return truncated(hi)+(atom*reset if hi >= RESET else 0.)

    if mode == 'M':
        a, _ = project(alive, a_atoms, ma, n, 128., False)
    else:
        reset = exp(-k*RESET) if mode == 'P' else RESET
        before = alive(RESET)
        boundaries = [0.]+[quantile_integral(ma*i/n) for i in range(1, n+1)]
        means = [(v-u)*n/ma for u, v in zip(boundaries, boundaries[1:])]
        coordinates = [-log(z)/k for z in means] if mode == 'P' else means
        require(min(coordinates) > 0, 'coordinates')
        a = [(x, ma/n) for x in coordinates]
    r, _ = project(ages, r_atoms, mr, n, WAIT, True)
    return (a, r), gain


def validate_bounds(v, upper, approximate, reference, maximum, envelope):
    mu, n = v['mu'], v['n']
    rate = mu**2/(4*SIGMA**2)
    while True:
        beta = (mu+sqrt(mu**2-2*rate*SIGMA**2))/SIGMA**2
        q = exp(rate*WAIT-beta*RESET)
        if q < 1.:
            break
        rate /= 2
    z = fsum(w*exp(-beta*x) for x, w in START[0])
    z += fsum(w*q*exp(-rate*s) for s, w in START[1])
    factor = z/(1.-q)
    horizon = 1+ceil(log(n)/(rate*STEP))
    finite = (horizon-1)/(n*(1-exp(-2*mu*RESET/SIGMA**2)))
    tail = factor*exp(-rate*STEP*horizon)
    residual = upper-min(approximate, reference)
    bounds = {'lambda': rate, 'factor': factor, 'k': horizon,
              'finite': finite, 'tail': tail, 'analytic': min(upper, finite+tail),
              'residual': residual, 'grid': max(residual, maximum),
              'continuous': max(residual, envelope)}
    for key, value in bounds.items():
        same(value, v['bounds'][key], key)


def verify(v, old):
    mu, n, length, mode = v['mu'], v['n'], v['L'], v['mode']
    state, total, truth, envelope, maximum = START, 0., 0., 0., 0.
    upper = potential(START, mu) if mu > 0 else None
    last, delta, defects, errors, gaps = 0., 0., 0., [], []
    require(v['ok'] and len(v['rows']) == length, 'length')
    names = ('cdf', 'pdf', 'exp', 'log', 'active', 'age', 'weighted', 'bigger')
    for i, saved in enumerate(v['rows'], 1):
        state, increment = evolve(state, mu, n, mode)
        current = forecast(START, i*STEP, mu)
        envelope = max(envelope, total+increment-truth, current-total)
        total += increment
        truth = current
        errors.append(abs(total-truth))
        maximum = max(maximum, errors[-1])
        mass = fsum(w for points in state for _, w in points)
        same(mass, 1., 'mass')
        for j, z in enumerate((i, truth, total, errors[-1], mass)):
            gaps.append(same(z, saved[j], (mu, n, mode, i, j)))
        if upper is not None:
            drift = total+potential(state, mu)-upper
            defects += abs(drift-last)
            last, delta = drift, max(delta, abs(drift))
            gaps.append(same(drift, saved[5], 'potential defect'))
        else:
            require(saved[5] is None, 'invalid drift')
        if length == 32 and mode == 'M':
            same(total, old[(mu, n)][i-1]['cumulative'], 'prior baseline')
        cost = dict(zip(names, saved[6:]))
        require(len(saved) == 14 and all(type(t) is int and t >= 0 for t in saved[6:]), 'cost')
        require(cost['active']+cost['weighted'] <= 50*n+2 and cost['age'] <= 52*n and
                cost['bigger'] == 0 and cost['weighted'] == (0 if mode == 'M' else n), 'budget')
    for j, name in enumerate(names, 6):
        values = [r[j] for r in v['rows']]
        require(v['total'][name] == sum(values) and v['peak'][name] == max(values), name)
    for key, value in dict(err=errors[-1], max=maximum, exact=truth, S=total).items():
        same(value, v[key], key)
    if upper is not None:
        for key, value in dict(upper=upper, terminalDrift=last, peakDrift=delta,
                               totalDefect=defects).items():
            same(value, v[key], key)
    if mode == 'P':
        same(defects, 0., 'P conservation')
        validate_bounds(v, upper, total, truth, maximum, envelope)
    return max(gaps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_pot.json')
    doc = json.loads(parser.parse_args().check.read_text(encoding='utf-8-sig'))
    old = json.loads((HERE/'route_quant.json').read_text(encoding='utf-8-sig'))
    baseline = {(v['mu'], v['n']): v['prefixes'] for v in old['trials']}
    require(doc['schema'] == 'hepta.hcsn.potential.v1' and
            doc['protocol'] == '4f3d3f453ad026d095e1599633fbca53012a335d', 'header')
    require(doc['parameters'] == dict(a=RESET, h=WAIT, sigma=SIGMA, dt=STEP) and
            doc['initial'] == old['initial'], 'input')
    expected = []
    for mu in (-.4, 0., .3, .15, .45):
        length = 64 if mu in (.15, .45) else 32
        for n in ([8, 32] if length == 64 else [4, 8, 16, 32]):
            for mode in ('MXP' if mu > 0 else 'MX'):
                expected.append((mu, n, length, mode))
    require(expected == [(r['mu'], r['n'], r['L'], r['mode']) for r in doc['trials']], 'grid')
    err = max(verify(v, baseline) for v in doc['trials'])
    print(json.dumps(dict(ok=True, trials=len(expected), prefixes=sum(x[2] for x in expected),
                          max_replay_gap=err)))


if __name__ == '__main__':
    main()
