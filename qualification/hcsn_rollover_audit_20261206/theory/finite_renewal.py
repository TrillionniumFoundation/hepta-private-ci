"""Exact finite-time constant-diffusion renewal statistics and density.

Positive reset margin and deterministic positive refractory delay are required.
No numerical time step appears. Atomic initial active and refractory laws are
supported; regular density samples are not silently treated as point masses.
"""
import numpy as np
from scipy.special import erfc, erfcx

if __package__:
    from .reset_operator import DomainError
else:
    from reset_operator import DomainError


def _arrays(*values):
    arrays = np.broadcast_arrays(*(np.asarray(v, dtype=np.float64) for v in values))
    if any(a.size == 0 or not np.all(np.isfinite(a)) for a in arrays):
        raise DomainError('nonempty finite numeric arguments required')
    return arrays


def _probability(value, name):
    if not np.all(np.isfinite(value)):
        raise DomainError(name+' is nonfinite')
    if np.any(value < -2e-10) or np.any(value > 1+2e-10):
        raise ArithmeticError(name+' exceeds probability bounds beyond roundoff')
    return np.clip(value, 0., 1.)


def first_passage(time, margin, mu, sigma):
    """CDF and density of a lower hit; both zero at nonpositive time.

    The positive-time CDF is defective for positive drift. The density is a
    regular density: an initial atom exactly on the boundary is not admitted.
    """
    t, x, drift, noise = _arrays(time, margin, mu, sigma)
    if np.any(x <= 0) or np.any(noise <= 0):
        raise DomainError('positive initial margin and sigma required')
    cdf, density = np.zeros_like(t), np.zeros_like(t)
    mask = t > 0
    tt, xx, mm, ss = t[mask], x[mask], drift[mask], noise[mask]
    scale = ss*np.sqrt(2*tt)
    a, b = (xx+mm*tt)/scale, (xx-mm*tt)/scale
    reflected = np.empty_like(a)
    positive = b >= 0
    reflected[positive] = .5*np.exp(-a[positive]**2)*erfcx(b[positive])
    # b<0 implies mu>0, so this exponential cannot overflow.
    reflected[~positive] = .5*np.exp(-2*mm[~positive]*xx[~positive]/ss[~positive]**2)*erfc(b[~positive])
    cdf[mask] = .5*erfc(a)+reflected
    log_density = np.log(xx)-np.log(ss)-.5*np.log(2*np.pi)-1.5*np.log(tt)-a*a
    density[mask] = np.exp(log_density)
    if not np.all(np.isfinite(density)):
        raise DomainError('first-passage density exceeds arithmetic range')
    return dict(cdf=_probability(cdf, 'first-hit CDF'), density=density)


def renewal_statistics(time, margin, mu, sigma, reset_margin, delay, max_terms=10000):
    """Exact expected count, event density, refractory mass, and active mass."""
    if not isinstance(max_terms, (int, np.integer)) or max_terms < 1:
        raise ValueError('max_terms must be a positive integer')
    t, x, drift, noise, g, d = _arrays(time, margin, mu, sigma, reset_margin, delay)
    if np.any(x <= 0) or np.any(g <= 0) or np.any(noise <= 0) or np.any(d <= 0):
        raise DomainError('positive margins, sigma and fixed refractory delay required')
    largest = float(np.max(np.maximum(t, 0)/d))
    if not np.isfinite(largest) or largest > max_terms:
        raise DomainError('exact finite sum exceeds declared max_terms; no silent truncation')
    terms = int(np.ceil(largest))
    count, lagged, rate, refractory = (np.zeros_like(t) for _ in range(4))
    for index in range(terms):
        shifted, distance = t-index*d, x+index*g
        hit = first_passage(shifted, distance, drift, noise)
        prior = first_passage(shifted-d, distance, drift, noise)['cdf']
        interval = hit['cdf']-prior
        if np.any(interval < -2e-12):
            raise ArithmeticError('first-hit CDF decreased with time')
        count += hit['cdf']
        lagged += prior
        rate += hit['density']
        refractory += np.maximum(interval, 0.)
    refractory = _probability(refractory, 'refractory mass')
    return dict(count=count, rate=rate, refractory=refractory, active=1-refractory,
                lagged_count=lagged, count_difference_error=refractory-(count-lagged))


def killed_density(time, initial_margin, position, mu, sigma):
    """Regular killed density; zero outside the positive half-line or at t<=0."""
    t, x, y, drift, noise = _arrays(time, initial_margin, position, mu, sigma)
    if np.any(x <= 0) or np.any(noise <= 0):
        raise DomainError('positive initial margin and sigma required')
    result = np.zeros_like(t)
    mask = (t > 0)&(y > 0)
    variance = noise[mask]**2*t[mask]
    exponent = -(y[mask]-x[mask]-drift[mask]*t[mask])**2/(2*variance)
    result[mask] = np.exp(exponent)/np.sqrt(2*np.pi*variance)*(-np.expm1(-2*x[mask]*y[mask]/variance))
    if not np.all(np.isfinite(result)):
        raise DomainError('killed density exceeds arithmetic range')
    return result


def completed_reset_density(time, distance, reset_margin, position, mu, sigma):
    """Exact convolution f_hit(distance) * p_killed(reset_margin), stably."""
    t, length, g, y, drift, noise = _arrays(time, distance, reset_margin, position, mu, sigma)
    if np.any(length <= 0) or np.any(g <= 0) or np.any(noise <= 0):
        raise DomainError('positive distances, reset margin and sigma required')
    result = np.zeros_like(t)
    mask = (t > 0)&(y > 0)
    tt, ll, gg, yy, mm, ss = (v[mask] for v in (t, length, g, y, drift, noise))
    variance = ss*ss*tt
    exponent = -((yy-ll-gg-mm*tt)**2+4*ll*np.maximum(yy-gg, 0))/(2*variance)
    boundary_factor = -np.expm1(-2*(yy*gg+ll*np.minimum(yy, gg))/variance)
    result[mask] = np.exp(exponent)/np.sqrt(2*np.pi*variance)*boundary_factor
    if not np.all(np.isfinite(result)):
        raise DomainError('reset density exceeds arithmetic range')
    return result


def active_density(time, position, margin, mu, sigma, reset_margin, delay, max_terms=10000):
    """Complete active regular density from a point active start at positive t."""
    t, y, x, drift, noise, g, d = _arrays(time, position, margin, mu, sigma, reset_margin, delay)
    if np.any(t <= 0):
        raise DomainError('point starts at t=0 are atoms; use population_state to retain them')
    if np.any(d <= 0) or np.any(g <= 0):
        raise DomainError('positive delay and reset margin required')
    largest = float(np.max(t/d))
    if not np.isfinite(largest) or largest > max_terms:
        raise DomainError('exact density sum exceeds declared max_terms')
    density = killed_density(t, x, y, drift, noise)
    for n in range(1, int(np.floor(largest))+1):
        density += completed_reset_density(t-n*d, x+(n-1)*g, g, y, drift, noise)
    if not np.all(np.isfinite(density)) or np.any(density < 0):
        raise ArithmeticError('invalid active density')
    return density


def _initial_law(active_margins, active_weights, ages, refractory_weights, delay):
    x, w, age, q = (np.asarray(v, dtype=np.float64) for v in
                    (active_margins, active_weights, ages, refractory_weights))
    if any(v.ndim != 1 or not np.all(np.isfinite(v)) for v in (x, w, age, q)):
        raise DomainError('initial atomic laws require finite one-dimensional arrays')
    if x.shape != w.shape or age.shape != q.shape:
        raise DomainError('initial locations and weights have different shapes')
    if np.any(x <= 0) or np.any(w < 0) or np.any(q < 0) or np.any(age < 0) or np.any(age >= delay):
        raise DomainError('invalid active margins, weights or refractory ages')
    if abs(float(w.sum()+q.sum())-1) > 1e-10:
        raise DomainError('combined initial active and refractory mass must equal one')
    return x, w, age, q


def population_statistics(time, active_margins, active_weights, ages, refractory_weights,
                          mu, sigma, reset_margin, delay, max_terms=10000):
    """Exact statistics for a finite mixture of active starts and initial ages."""
    if not np.isfinite(delay) or delay <= 0:
        raise DomainError('positive scalar fixed delay required')
    x, w, age, q = _initial_law(active_margins, active_weights, ages, refractory_weights, delay)
    t = np.asarray(time, dtype=np.float64)
    if t.size == 0 or not np.all(np.isfinite(t)):
        raise DomainError('finite nonempty observation times required')
    count, rate, refractory, lagged, initial = (np.zeros_like(t) for _ in range(5))
    for initial_x, mass in zip(x, w):
        result = renewal_statistics(t, initial_x, mu, sigma, reset_margin, delay, max_terms)
        count += mass*result['count']
        rate += mass*result['rate']
        refractory += mass*result['refractory']
        lagged += mass*result['lagged_count']
    for initial_age, mass in zip(age, q):
        release = delay-initial_age
        result = renewal_statistics(t-release, reset_margin, mu, sigma, reset_margin, delay, max_terms)
        count += mass*result['count']
        rate += mass*result['rate']
        refractory += mass*result['refractory']
        lagged += mass*result['lagged_count']
        # Initial refractory mass is a separate term, not a new event at time 0.
        initial += mass*((t >= 0)&(t < release))
    refractory = _probability(refractory+initial, 'population refractory mass')
    return dict(count=count, rate=rate, refractory=refractory, active=1-refractory,
                initial_refractory=initial, lagged_count=lagged,
                count_difference_error=refractory-initial-(count-lagged))


def population_state(time, positions, age_positions, active_margins, active_weights,
                     ages, refractory_weights, mu, sigma, reset_margin, delay, max_terms=10000):
    """Regular density samples plus explicit atoms of the complete two-part state.

    Density samples are evaluations, not bin masses. Reusing them as an
    initial atomic law requires caller-specified quadrature and its error check.
    """
    if not np.isfinite(time) or time < 0 or not np.isfinite(delay) or delay <= 0:
        raise DomainError('nonnegative scalar time and positive scalar delay required')
    x, w, ages0, q = _initial_law(active_margins, active_weights, ages, refractory_weights, delay)
    y, aa = np.asarray(positions, dtype=np.float64), np.asarray(age_positions, dtype=np.float64)
    if not np.all(np.isfinite(y)) or not np.all(np.isfinite(aa)) or np.any(aa < 0) or np.any(aa > delay):
        raise DomainError('finite state evaluation locations and ages in [0,d] required')
    density = np.zeros_like(y)
    active_atoms, age_atoms = [], []
    for initial_x, mass in zip(x, w):
        if time == 0:
            active_atoms.append(dict(position=float(initial_x), mass=float(mass)))
        else:
            density += mass*active_density(time, y, initial_x, mu, sigma, reset_margin, delay, max_terms)
    for initial_age, mass in zip(ages0, q):
        elapsed = time-(delay-initial_age)
        if elapsed < 0:
            age_atoms.append(dict(age=float(initial_age+time), mass=float(mass)))
        elif elapsed == 0:
            active_atoms.append(dict(position=float(reset_margin), mass=float(mass)))
        else:
            density += mass*active_density(elapsed, y, reset_margin, mu, sigma, reset_margin, delay, max_terms)
    age_density = population_statistics(time-aa, x, w, ages0, q, mu, sigma, reset_margin, delay, max_terms)['rate']
    statistics = population_statistics(time, x, w, ages0, q, mu, sigma, reset_margin, delay, max_terms)
    return dict(active_density=density, active_atoms=active_atoms,
                refractory_age_density=age_density, refractory_age_atoms=age_atoms,
                statistics=statistics)
