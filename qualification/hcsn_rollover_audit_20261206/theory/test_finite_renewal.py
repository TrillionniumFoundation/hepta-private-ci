"""Independent quadrature, exact-cycle Monte Carlo, and complete-state checks."""
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time
import warnings

import numpy as np
import scipy
from scipy.integrate import quad

if __package__:
    from .finite_renewal import first_passage, renewal_statistics, killed_density
    from .finite_renewal import completed_reset_density, active_density, population_statistics, population_state
else:
    from finite_renewal import first_passage, renewal_statistics, killed_density
    from finite_renewal import completed_reset_density, active_density, population_statistics, population_state


HERE = Path(__file__).resolve().parent
TIMES = np.array([.1, .3, .7, 1.4, 3.])


def integrate(function, low, high, points=None):
    return quad(lambda value: float(function(value)), low, high,
                epsabs=2e-10, epsrel=2e-9, limit=250, points=points)[0]


def first_hit_checks():
    cases = [(.05, .3, -.4, .7), (1., .4, 0., 1.), (3., 1., .5, .6),
             (1e-4, .01, -.2, .7), (2., 1e-4, -.3, .7), (.1, 2., .4, .2),
             (.03, .03, -12., .04)]
    rows, laplace = [], []
    for t, x, mu, sigma in cases:
        # Change variables in the density integral, z=x/(sigma*sqrt(time)),
        # so that a near-zero hitting-time peak cannot be missed by quadrature.
        lower, constant = x/(sigma*np.sqrt(t)), mu*x/(sigma*sigma)
        function = lambda z: np.sqrt(2/np.pi)*np.exp(-.5*(z+constant/z)**2)
        peak = np.sqrt(abs(constant))
        measured = (integrate(function, lower, peak)+integrate(function, peak, np.inf)
                    if peak > lower else integrate(function, lower, np.inf))
        exact = float(first_passage(t, x, mu, sigma)['cdf'])
        rows.append(dict(time=t, margin=x, mu=mu, sigma=sigma, cdf=exact,
                         integrated_density=measured, absolute_error=abs(measured-exact)))
    for mu, discount in itertools.product([-.45, 0., .35], [.2, .9]):
        x, sigma = .4, .7
        mode = 2*x*x/(np.sqrt(9*sigma**4+4*mu*mu*x*x)+3*sigma*sigma)
        function = lambda s: np.exp(-discount*s)*first_passage(s, x, mu, sigma)['density']
        measured = integrate(function, 0., mode)+integrate(function, mode, np.inf)
        rate = (mu+np.sqrt(mu*mu+2*discount*sigma*sigma))/(sigma*sigma)
        exact = np.exp(-rate*x)
        laplace.append(dict(mu=mu, discount=discount, integral=measured,
                            expected=float(exact), absolute_error=float(abs(measured-exact))))
    return dict(cdf_rows=rows, laplace_rows=laplace)


def density_checks():
    convolution_error, component_mass_error = 0., 0.
    for t, length, mu, y in itertools.product([.15, .7], [.2, .8], [-.4, .3], [.15, .5, 1.1]):
        g, sigma = .5, .7
        measured = integrate(lambda s: first_passage(s, length, mu, sigma)['density']
                             *killed_density(t-s, g, y, mu, sigma), 0., t)
        exact = float(completed_reset_density(t, length, g, y, mu, sigma))
        convolution_error = max(convolution_error, abs(measured-exact))
    for t, length, mu in itertools.product([.15, .7], [.2, .8], [-.4, .3]):
        g, sigma = .5, .7
        function = lambda y: completed_reset_density(t, length, g, y, mu, sigma)
        measured = integrate(function, 0., g)+integrate(function, g, np.inf)
        exact = float(first_passage(t, length, mu, sigma)['cdf']-first_passage(t, length+g, mu, sigma)['cdf'])
        component_mass_error = max(component_mass_error, abs(measured-exact))
    masses = []
    for mu, t in itertools.product([-.45, 0., .35], TIMES):
        x, sigma, g, d = .4, .7, .6, .15
        function = lambda y: active_density(t, y, x, mu, sigma, g, d)
        mass = integrate(function, 0., g)+integrate(function, g, np.inf)
        state = renewal_statistics(t, x, mu, sigma, g, d)
        masses.append(dict(mu=mu, time=float(t), integrated_active=mass,
                           refractory=float(state['refractory']),
                           mass_error=abs(mass+float(state['refractory'])-1)))
    return dict(convolution_max_abs=convolution_error, component_mass_max_abs=component_mass_error,
                full_mass_rows=masses)


def composition_checks():
    s, t, x, mu, sigma, g, d = .31, .11, .4, -.35, .6, .7, .2
    rho = lambda y: active_density(s, y, x, mu, sigma, g, d)
    age_law = lambda age: renewal_statistics(s-age, x, mu, sigma, g, d)['rate']
    active_count = integrate(lambda y: rho(y)*renewal_statistics(t, y, mu, sigma, g, d)['count'], 0., np.inf)
    age_count = integrate(lambda age: age_law(age)*renewal_statistics(t-d+age, g, mu, sigma, g, d)['count'], 0., d)
    previous = float(renewal_statistics(s, x, mu, sigma, g, d)['count'])
    expected = float(renewal_statistics(s+t, x, mu, sigma, g, d)['count'])
    locations = []
    for y in [.2, .65, 1.1]:
        active_part = integrate(lambda margin: rho(margin)*active_density(t, y, margin, mu, sigma, g, d), 0., np.inf)
        def released(age):
            elapsed = t-d+age
            return age_law(age)*active_density(elapsed, y, g, mu, sigma, g, d) if elapsed > 0 else 0.
        age_part = integrate(released, max(0., d-t), d)
        direct = float(active_density(s+t, y, x, mu, sigma, g, d))
        locations.append(dict(position=y, composed=active_part+age_part, direct=direct,
                               absolute_error=abs(active_part+age_part-direct)))
    return dict(split=s, continuation=t, composed_count=previous+active_count+age_count,
                direct_count=expected, count_error=abs(previous+active_count+age_count-expected),
                density_rows=locations)


def age_checks():
    mu, sigma, g, d = -.45, .7, .6, .15
    law = dict(active_margins=[.3, .8], active_weights=[.5, .25],
               ages=[.04, .12], refractory_weights=[.15, .1])
    t = .1
    stats = population_statistics(t, **law, mu=mu, sigma=sigma, reset_margin=g, delay=d)
    profile = lambda y: population_state(t, y, [0.], **law, mu=mu, sigma=sigma, reset_margin=g, delay=d)['active_density']
    active = integrate(profile, 0., g)+integrate(profile, g, np.inf)
    age_density = integrate(lambda age: population_statistics(t-age, **law, mu=mu, sigma=sigma, reset_margin=g, delay=d)['rate'], 0., d)
    state = population_state(t, [.2, .6, 1.], [0., .075, d], **law, mu=mu, sigma=sigma, reset_margin=g, delay=d)
    age_atom_mass = sum(v['mass'] for v in state['refractory_age_atoms'])
    solo = dict(active_margins=[], active_weights=[], ages=[.04], refractory_weights=[1.])
    release = d-.04
    released = population_state(release, [.2, .6], [0., .1], **solo, mu=mu, sigma=sigma, reset_margin=g, delay=d)
    waiting = population_state(.02, [.2, .6], [0., .1], **solo, mu=mu, sigma=sigma, reset_margin=g, delay=d)
    return dict(mixture_active=active, mixture_refractory=float(stats['refractory']),
                mixture_mass_error=abs(active+float(stats['refractory'])-1),
                age_density_plus_atoms_error=abs(age_density+age_atom_mass-float(stats['refractory'])),
                retained_age_atoms=state['refractory_age_atoms'],
                waiting_refractory=float(waiting['statistics']['refractory']),
                released_active_atoms=released['active_atoms'],
                released_age_atoms=released['refractory_age_atoms'],
                released_regular_density_max=float(np.max(released['active_density'])),
                release_event_count=float(released['statistics']['count']))


def simulate(rng, mu, sigma, g, d, count=100000, mixture=False):
    if mixture:
        categories = rng.choice(4, size=count, p=[.5, .25, .15, .1])
        distance = np.choose(categories, [.3, .8, g, g])
        release = np.choose(categories, [0., 0., d-.04, d-.12])
    else:
        distance, release = np.full(count, .4), np.zeros(count)
    def first_hit(length):
        lengths = np.broadcast_to(length, (count,))
        if mu == 0:
            return (lengths/(sigma*rng.normal(size=count)))**2
        duration = rng.wald(lengths/abs(mu), lengths*lengths/(sigma*sigma))
        if mu > 0:
            duration = np.where(rng.random(count) < np.exp(-2*mu*lengths/(sigma*sigma)), duration, np.inf)
        return duration
    event = release+first_hit(distance)
    samples = np.zeros((len(TIMES), count), dtype=np.int16)
    refractory = (TIMES[:, None] < release[None, :])
    for _ in range(int(np.ceil(TIMES.max()/d))):
        samples += event[None, :] <= TIMES[:, None]
        refractory |= (event[None, :] <= TIMES[:, None])&(TIMES[:, None] < event[None, :]+d)
        event = event+d+first_hit(g)
    if mixture:
        expected = population_statistics(TIMES, [.3, .8], [.5, .25], [.04, .12], [.15, .1], mu, sigma, g, d)
    else:
        expected = renewal_statistics(TIMES, .4, mu, sigma, g, d)
    means, se = samples.mean(axis=1), samples.std(axis=1, ddof=1)/np.sqrt(count)
    fractions = refractory.mean(axis=1)
    rse = np.sqrt(fractions*(1-fractions)/count)
    return dict(mu=mu, mixed_initial_law=mixture, paths=count, times=TIMES.tolist(),
                count_mean=means.tolist(), count_se=se.tolist(), analytic_count=expected['count'].tolist(),
                refractory_fraction=fractions.tolist(), refractory_se=rse.tolist(), analytic_refractory=expected['refractory'].tolist(),
                count_tolerance_fraction=float(np.max(abs(means-expected['count'])/(5*se+5e-4))),
                refractory_tolerance_fraction=float(np.max(abs(fractions-expected['refractory'])/(5*rse+5e-4))))


def main():
    started = time.perf_counter()
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter('always')
        first, density, composition, ages = first_hit_checks(), density_checks(), composition_checks(), age_checks()
        rng = np.random.default_rng(20261207)
        monte_carlo = [simulate(rng, mu, .7, .6, .15) for mu in [-.45, 0., .35]]
        monte_carlo.append(simulate(rng, -.45, .7, .6, .15, mixture=True))
    support = dict(by_delay=float(first_passage(0., .25, 0., 1.)['cdf']),
                   by_delay_plus_point02=float(first_passage(.02, .25, 0., 1.)['cdf']),
                   delay=.2, extra_numerical_delay=0.)
    gates = dict(cdf=max(v['absolute_error'] for v in first['cdf_rows']) < 2e-9,
                 laplace=max(v['absolute_error'] for v in first['laplace_rows']) < 2e-8,
                 density_convolution=density['convolution_max_abs'] < 3e-8 and density['component_mass_max_abs'] < 3e-8,
                 total_mass=max(v['mass_error'] for v in density['full_mass_rows']) < 3e-8,
                 state_composition=composition['count_error'] < 5e-8 and max(v['absolute_error'] for v in composition['density_rows']) < 5e-8,
                 initial_ages=ages['mixture_mass_error'] < 3e-8 and ages['age_density_plus_atoms_error'] < 3e-8,
                 release_atom=ages['waiting_refractory'] == 1 and ages['released_active_atoms'] == [dict(position=.6, mass=1.)] and ages['released_regular_density_max'] == 0 and ages['release_event_count'] == 0 and not ages['released_age_atoms'],
                 monte_carlo=all(max(row['count_tolerance_fraction'], row['refractory_tolerance_fraction']) <= 1 for row in monte_carlo),
                 no_added_tick=support['by_delay'] == 0 and support['by_delay_plus_point02'] > 0)
    files = ['FINITE_RENEWAL.md', 'FINITE_RENEWAL_PROTOCOL.md', 'finite_renewal.py', 'test_finite_renewal.py']
    report = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  source_sha256={name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in files},
                  first_passage=first, active_density=density, state_composition=composition,
                  initial_ages=ages, monte_carlo=monte_carlo, second_event_support=support,
                  warnings=[str(w.message) for w in recorded], gates={k:bool(v) for k,v in gates.items()},
                  all_pass=bool(all(gates.values())), seconds=time.perf_counter()-started)
    (HERE/'finite_renewal_results.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(gates=report['gates'], warnings=report['warnings'], seconds=report['seconds'])))
    if not all(gates.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()

