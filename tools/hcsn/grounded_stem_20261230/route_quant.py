"""Independent standard-library erfc replay of population quantile propagation."""
import argparse
import json
from math import ceil, erfc, exp, fsum, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEP, RESET, WAIT, SIGMA, STEPS = .25, 1., .5, .7, 32
START = ([(.125, .1), (.5, .2), (1.25, .2), (3., .1)],
         [(0., .1), (.125, .1), (.25, .1), (.375, .1)])
SQRT2 = sqrt(2.)


def require(b, message):
    if not b:
        raise ValueError(message)


def cdf(x):
    return .5*erfc(-x/SQRT2)


def hit(x, u, mu):
    if u <= 0:
        return 0.
    scale, offset = SIGMA*sqrt(u), mu*u
    return cdf((-x-offset)/scale)+exp(-2*mu*x/SIGMA**2)*cdf((-x+offset)/scale)


def fresh(x, t, mu):
    return fsum(hit(x+j*RESET, t-j*WAIT, mu) for j in range(ceil(t/WAIT)))


def forecast(state, t, mu):
    active, refractory = state
    return (fsum(w*fresh(x, t, mu) for x, w in active) +
            fsum(w*fresh(RESET, t-WAIT+s, mu) for s, w in refractory))


def project(continuous, atoms, total, n, upper, ages):
    if total == 0:
        return [], 0.
    unique = sorted(set(x for x, w in atoms))

    def value(y, closed=True):
        return continuous(y)+fsum(w for x, w in atoms if x < y or (closed and x == y))

    def inverse(prob):
        for x, left, right in jumps:
            if left < prob <= right:
                return x
        lo, hi = 0., upper
        while value(hi) < prob:
            require(not ages and hi < 1.e4, 'tail')
            hi *= 2
        for _ in range(51):
            z = (lo+hi)/2
            if value(z) >= prob:
                hi = z
            else:
                lo = z
        return hi

    jumps = [(x, value(x, False), value(x)) for x in unique]
    grid = [inverse(total*(i+.5)/n) for i in range(n)]
    require(all((0 <= x < WAIT if ages else x > 0) for x in grid) and grid == sorted(grid), 'support')
    reduced, residual = [], 0.
    for x in sorted(set(grid)):
        lo = sum(v < x for v in grid)/n
        hi = sum(v <= x for v in grid)/n
        residual = max(residual, abs(value(x, False)/total-lo), abs(value(x)/total-hi))
        reduced.append((x, total*grid.count(x)/n))
    return reduced, residual


def evolve(state, mu, n):
    active, old = state
    cells = [(x, STEP, w) for x, w in active]
    a_atoms, r_atoms = [], []
    for age, w in old:
        release = WAIT-age
        if release > STEP:
            r_atoms.append((age+STEP, w))
        elif release == STEP:
            a_atoms.append((RESET, w))
        else:
            cells.append((RESET, STEP-release, w))
    components = [(x, t, w, hit(x, t, mu)) for x, t, w in cells]
    gain = fsum(w*hitprob for _, _, w, hitprob in components)
    ma = fsum(w for _, w in a_atoms)+fsum(w*(1-hitprob) for _, _, w, hitprob in components)
    mr = fsum(w for _, w in r_atoms)+gain
    # Integrate the two Gaussian images from y to infinity, subtract from survival.
    terms = [(x+mu*t, mu*t-x, SIGMA*sqrt(t), exp(-2*mu*x/SIGMA**2), w, 1-p)
             for x, t, w, p in components]

    def alive(y):
        return fsum(w*(survival-cdf((m-y)/scale)+c*cdf((r-y)/scale))
                    for m, r, scale, c, w, survival in terms)

    def ages(age):
        if age >= STEP:
            return gain
        return fsum(w*(fraction-hit(x, t-age, mu)) for x, t, w, fraction in components)

    a, d1 = project(alive, a_atoms, ma, n, 8., False)
    r, d2 = project(ages, r_atoms, mr, n, WAIT, True)
    return (a, r), dict(gain=gain, active=ma, refractory=mr, distance=max(d1, d2),
                        point_count=len(a)+len(r), atom_r=fsum(w for _, w in r_atoms),
                        atom_a=fsum(w for _, w in a_atoms))

TOL = 1.e-8


def same(actual, expected, context):
    require(abs(actual-expected) <= TOL, f'{context}: {actual} != {expected}')
    return abs(actual-expected)


def verify(row, mu, n):
    require((row['mu'], row['n'], row['ok']) == (mu, n, True), 'trial')
    require(len(row['steps']) == len(row['prefixes']) == STEPS, 'length')
    states, logs, discrepancies = [START], [], []
    for i, saved in enumerate(row['steps']):
        state, log = evolve(states[-1], mu, n)
        log['mass_error'] = abs(fsum(w for pts in state for _, w in pts)-1.)
        require(log['distance'] <= .5/n+TOL and log['mass_error'] <= TOL, 'projection')
        for key, value in log.items():
            discrepancies.append(same(value, saved[key], (mu, n, i+1, key)))
        states.append(state)
        logs.append(log)
    table = [[forecast(st, k*STEP, mu) for k in range(STEPS-i+1)]
             for i, st in enumerate(states)]
    same(max(v['distance'] for v in logs), row['max_cdf'], 'max_cdf')
    same(max(v['mass_error'] for v in logs), row['mass_error'], 'mass_error')
    same(max(v['point_count'] for v in logs), row['max_points'], 'max_points')
    errors = []
    for k, saved in enumerate(row['prefixes'], 1):
        total = fsum(item['gain'] for item in logs[:k])
        reference = table[0][k]
        local = [table[i][k-i]-(table[i-1][k-i+1]-logs[i-1]['gain'])
                 for i in range(1, k)]
        identity = abs(total-reference-fsum(local))
        absolute = fsum(map(abs, local))
        errors.append(abs(total-reference))
        coarse = fsum(ceil(j*STEP/WAIT) for j in range(1, k))/(2*n)
        budget = []
        for i, value in enumerate(local, 1):
            span = ceil((k-i)*STEP/WAIT)
            if mu > 0:
                span = min(span, 1/(1-exp(-2*mu*RESET/SIGMA**2)))
            z = (span*logs[i-1]['active']+logs[i-1]['refractory'])/(2*n)
            require(abs(value) <= z+TOL, 'individual defect')
            budget.append(z)
        worst = fsum(budget)
        require(identity <= TOL and errors[-1] <= absolute+TOL and
                absolute <= worst+TOL and worst <= coarse+TOL, 'bounds')
        values = dict(step=k, exact=reference, cumulative=total, error=errors[-1],
                      absolute=absolute, identity_error=identity, worst=worst, coarse=coarse)
        for key, value in values.items():
            discrepancies.append(same(value, saved[key], (mu, n, k, key)))
    same(max(errors), row['max_error'], 'max_error')
    return max(discrepancies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', type=Path, default=HERE/'route_quant.json')
    report = json.loads(parser.parse_args().check.read_text(encoding='utf-8-sig'))
    require(report['schema'] == 'hepta.hcsn.quantile.v1', 'schema')
    require(report['protocol'] == '75421b866475847c5ffebec99cf686e795f593f6', 'protocol')
    require(report['parameters'] == dict(a=RESET, h=WAIT, sigma=SIGMA, dt=STEP, steps=STEPS), 'params')
    require(tuple([tuple(z) for z in report['initial'][k]] for k in ('a', 'r')) == START, 'start')
    ns = [4, 8, 16, 32]
    tasks = [(mu, n) for mu in (-.4, 0., .3) for n in ns]
    require(len(report['trials']) == len(tasks) and len(report['tight']) == len(ns), 'cases')
    t = .0625
    point, spread = hit(1., t, 0.), (hit(.1, t, 0.)+hit(1.9, t, 0.))/2.
    for field, value in dict(point=point, spread=spread, difference=abs(point-spread)).items():
        same(value, report['same_mean'][field], field)
    endpoint, _ = evolve(([], [(0., .5), (WAIT-STEP, .5)]), 0., 4)
    require(endpoint == ([(RESET, .5)], [(STEP, .5)]) and
            report['endpoint'] == dict(a=[[RESET, .5]], r=[[STEP, .5]]), 'endpoint')
    for n, saved in zip(ns, report['tight']):
        atoms = [(1.e-6, .5/n), (4., 1.-.5/n)]
        out, residual = project(lambda x: 0., atoms, 1., n, 8., False)
        gap = abs(forecast((atoms, []), t, 0.)-forecast((out, []), t, 0.))
        same(residual, .5/n, 'tight residue')
        for key, value in dict(n=n, error=gap, bound=.5/n, fraction=2*n*gap).items():
            same(value, saved[key], 'tight check')
    maximum = max(verify(row, mu, n) for row, (mu, n) in zip(report['trials'], tasks))
    print(json.dumps(dict(trials=len(tasks), prefixes=STEPS*len(tasks),
                          max_replay_gap=maximum, tolerance=TOL, ok=True)))


if __name__ == '__main__':
    main()
