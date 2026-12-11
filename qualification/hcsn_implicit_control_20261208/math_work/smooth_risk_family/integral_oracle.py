"""Independent FPT / killed-Green quadrature with the TRUE hit renewal.

No import from the candidate model. The source is evaluated using the
regularized incomplete beta identity, independently of its elementary
evaluation in model.py. No f_p is used in place of a hitting transform.
"""
import math
from scipy.integrate import quad
from scipy.special import betainc


def hit_transform(y, drift, sigma, discount):
    if y <= 0:
        return 1., 0.
    scale = (y/sigma)**2
    drift_scale = drift*y/(sigma*sigma)
    def integrand(t):
        if t <= 0:
            return 0.
        exponent = -.5*(1+drift_scale*t)**2/t-discount*scale*t
        return math.exp(exponent)/(math.sqrt(2*math.pi)*t**1.5)
    return quad(integrand, 0., math.inf, epsabs=2e-12, epsrel=2e-12, limit=200)


def source(y, drift, sigma, discount, amplitude, kappa, shape):
    h = math.exp(-kappa*max(y, 0.))
    z = -math.expm1(-kappa*max(y, 0.))
    # f-h*f_h = I_h(2,p-1). This avoids cancellation in a different way
    # from the candidate's expm1/Taylor evaluation.
    curvature = 1. if shape == 2 else z**(shape-2)
    return amplitude*(discount*float(betainc(2., shape-1., h))
                      +.5*sigma*sigma*kappa*kappa*shape*(shape-1)*h*h*curvature)


def killed_potential(y, drift, sigma, discount, reward):
    if y <= 0:
        return 0., 0.
    root = math.sqrt(drift*drift+2*discount*sigma*sigma)
    alpha, beta = root/(sigma*sigma), drift/(sigma*sigma)
    def integrand(z):
        green = (math.exp(beta*(z-y)-alpha*abs(z-y))
                 *(-math.expm1(-2*alpha*min(y,z)))/root)
        return green*reward(z)
    lo, e_lo = quad(integrand, 0., y, epsabs=2e-11, epsrel=3e-12, limit=200)
    hi, e_hi = quad(integrand, y, math.inf, epsabs=2e-11, epsrel=3e-12, limit=200)
    return lo+hi, e_lo+e_hi


def renewal_value(state, drift, sigma, discount, boundary, reset, delay,
                  amplitude, kappa, shape):
    y, gap = max(state-boundary, 0.), max(reset-boundary, 0.)
    hit, hit_error = hit_transform(y, drift, sigma, discount)
    reset_hit, reset_hit_error = hit_transform(gap, drift, sigma, discount)
    reward = lambda z: source(z, drift, sigma, discount, amplitude, kappa, shape)
    potential, potential_error = killed_potential(y, drift, sigma, discount, reward)
    reset_potential, reset_potential_error = killed_potential(gap, drift, sigma, discount, reward)
    delta = math.exp(-discount*delay)
    denominator = 1-delta*reset_hit
    if denominator <= 0:
        raise ValueError('The true-hit renewal denominator must be positive')
    reset_value = (reset_potential+reset_hit)/denominator
    value = potential+hit*(1+delta*reset_value)
    return {'value': value, 'reset_value': reset_value, 'hit': hit,
            'reset_hit': reset_hit, 'true_renewal_denominator': denominator,
            'running_potential': potential, 'reset_running_potential': reset_potential,
            'quadrature_absolute_error_estimates':
                [hit_error, reset_hit_error, potential_error, reset_potential_error]}


def global_objective_value(state, drift, sigma, discount, boundary, reset, delay,
                           amplitude, kappa, shape, reward_slope, reset_cost, penalty):
    """Evaluate the same fixed policy with q*x-penalty*g and cost c+penalty."""
    risk = renewal_value(state, drift, sigma, discount, boundary, reset, delay,
                         amplitude, kappa, shape)
    reward = lambda y: reward_slope*(boundary+y)
    linear_x, error_x = killed_potential(max(state-boundary, 0.), drift, sigma, discount, reward)
    linear_a, error_a = killed_potential(max(reset-boundary, 0.), drift, sigma, discount, reward)
    source_x = linear_x-penalty*risk['running_potential']
    source_a = linear_a-penalty*risk['reset_running_potential']
    cost = reset_cost+penalty
    reset_value = (source_a-cost*risk['reset_hit'])/risk['true_renewal_denominator']
    value = source_x+risk['hit']*(-cost+math.exp(-discount*delay)*reset_value)
    return {'value': value, 'reset_value': reset_value,
            'linear_source_integral_errors': [error_x, error_a], 'risk': risk}
