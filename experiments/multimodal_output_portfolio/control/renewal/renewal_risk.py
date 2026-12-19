"""Signed count and terminal-voltage entropic utility for frozen reset Brownian motion.

Analytic truncation bounds below do not enclose floating-point rounding error.
No independence of the count and terminal voltage is assumed.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.special import erfcx, log_ndtr

from renewal_reference import renewal_mean


def _validate(v, mu, sigma, barrier, time, reward, eta, tolerance, max_terms):
    if not all(math.isfinite(float(x)) for x in
               (v, mu, sigma, barrier, time, reward, eta, tolerance)):
        raise ValueError('All scalar inputs must be finite')
    if barrier <= 0 or sigma <= 0 or v >= barrier or time < 0 or eta < 0:
        raise ValueError('Require b>0, sigma>0, v<b, time>=0, eta>=0')
    if not 0 < tolerance < 1e-2 or type(max_terms) is not int or max_terms < 1:
        raise ValueError('Invalid truncation contract')


def _logdiff(larger, smaller):
    if smaller > larger:
        raise ArithmeticError('Probability difference lost numerical ordering')
    if larger == smaller:
        return -math.inf
    if smaller == -math.inf:
        return larger
    return larger + math.log(-math.expm1(smaller-larger))


def log_hit_survival(distance, mu, sigma, time):
    """Both log probabilities; compute the smaller probability directly."""
    if distance <= 0 or sigma <= 0 or time <= 0:
        raise ValueError('Positive distance, sigma and time required')
    scale = sigma*math.sqrt(time)
    z, rz = (mu*time-distance)/scale, (-mu*time-distance)/scale
    if not math.isfinite(z+rz):
        raise ArithmeticError('First-passage range exceeded')
    if rz <= 0:
        image = -math.log(2.)-.5*z*z+math.log(float(erfcx(-rz/math.sqrt(2.))))
    else:
        image = 2*mu*distance/(sigma*sigma)+float(log_ndtr(rz))
    hit = min(0., float(np.logaddexp(float(log_ndtr(z)), image)))
    if hit <= -math.log(2.):
        return hit, math.log1p(-math.exp(hit))
    survive = _logdiff(float(log_ndtr(-z)), image)
    if survive == -math.inf:
        raise ArithmeticError('Survival probability needs greater numerical precision')
    return math.log1p(-math.exp(survive)), survive


def _tail_logs(k, v, mu, sigma, barrier, time, s):
    """Positive MGF tail and centered-expm1 absolute tail, in log units."""
    variance = sigma*sigma*time
    n0 = k+1
    distance = n0*barrier-v-max(mu, 0.)*time
    if distance <= 0:
        return math.inf, math.inf
    if variance <= 0 or not math.isfinite(variance):
        raise ArithmeticError('Tail variance range exceeded')
    h = barrier*distance/variance+barrier*barrier/(2*variance)
    leading = math.log(2.)-distance*distance/(2*variance)
    log_tail = math.inf
    if s-h < 0:
        log_tail = leading+s*n0-math.log(-math.expm1(s-h))
    log_centered = math.inf
    positive_s = max(s, 0.)
    if positive_s-h < 0 and s != 0:
        rho = math.exp(positive_s-h)
        one_minus = -math.expm1(positive_s-h)
        factor = n0/one_minus+rho/(one_minus*one_minus)
        log_centered = leading+positive_s*n0+math.log(abs(s))+math.log(factor)
    return log_tail, log_centered


def count_ce(v, mu, sigma, barrier, time, reward, eta, *, tolerance=1e-11,
             max_terms=100000):
    """CE of reward*N, for reward of either sign, with mathematical tail bounds."""
    _validate(v, mu, sigma, barrier, time, reward, eta, tolerance, max_terms)
    if time == 0 or reward == 0:
        return dict(lower=0., upper=0., estimate=0., terms=0,
                    method='degenerate', truncation_gap_bound=0.,
                    floating_point_enclosure=False)
    if eta == 0:
        value = renewal_mean(v, mu, sigma, barrier, time,
            tail_tolerance=min(.5, tolerance/max(abs(reward), 1.)), max_terms=max_terms)
        first = reward*value.count_mean_partial
        last = reward*(value.count_mean_partial+value.count_tail_bound)
        return dict(lower=min(first,last), upper=max(first,last), estimate=(first+last)/2,
                    terms=value.terms, method='expectation',
                    truncation_gap_bound=abs(reward)*value.count_tail_bound,
                    floating_point_enclosure=False)
    s = -eta*reward
    if s == 0 or not math.isfinite(s):
        raise ArithmeticError('Risk product outside floating-point range')
    previous = log_hit_survival(barrier-v, mu, sigma, time)
    log_partial = previous[1]
    centered_terms = []
    centered_possible = abs(s) <= 1e-4
    for n in range(1, max_terms+1):
        following = log_hit_survival((n+1)*barrier-v, mu, sigma, time)
        if previous[0] <= -math.log(2.):
            log_probability = _logdiff(previous[0], following[0])
        else:
            log_probability = _logdiff(following[1], previous[1])
        log_partial = float(np.logaddexp(log_partial, s*n+log_probability))
        if centered_possible:
            centered_terms.append(math.exp(log_probability)*math.expm1(s*n))
        log_tail, log_centered_tail = _tail_logs(n, v, mu, sigma, barrier, time, s)
        if centered_possible and math.isfinite(log_centered_tail):
            delta = math.fsum(centered_terms)
            if abs(delta) <= .25:
                tail = math.exp(log_centered_tail)
                total = 1.+delta
                if s > 0:
                    gap = math.log1p(tail/total)/eta
                    lower, upper = -math.log1p(delta+tail)/eta, -math.log1p(delta)/eta
                elif tail < total:
                    gap = -math.log1p(-tail/total)/eta
                    lower, upper = -math.log1p(delta)/eta, -math.log1p(delta-tail)/eta
                else:
                    gap = math.inf
                if gap <= tolerance:
                    return dict(lower=lower, upper=upper, estimate=(lower+upper)/2,
                        terms=n, method='centered_expm1', truncation_gap_bound=gap,
                        log_centered_tail=log_centered_tail, centered_partial=delta,
                        floating_point_enclosure=False)
            else:
                centered_possible = False
                centered_terms.clear()
        if math.isfinite(log_tail) and math.isfinite(log_partial):
            gap = float(np.logaddexp(0., log_tail-log_partial))/eta
            if gap <= tolerance and not centered_possible:
                upper = -log_partial/eta
                lower = upper-gap
                return dict(lower=lower, upper=upper, estimate=(lower+upper)/2,
                    terms=n, method='positive_probability_series', truncation_gap_bound=gap,
                    log_mgf_partial=log_partial, log_mgf_tail_bound=log_tail,
                    floating_point_enclosure=False)
        previous = following
    raise RuntimeError('Declared count-risk term limit exhausted')


def joint_ce(v, mu, sigma, barrier, time, count_reward, terminal_coefficient, eta,
             *, tolerance=1e-11, max_terms=100000):
    """CE(r*N+q*V) via an exact constant-drift change of path measure."""
    _validate(v, mu, sigma, barrier, time, count_reward, eta, tolerance, max_terms)
    q = float(terminal_coefficient)
    if not math.isfinite(q):
        raise ValueError('Terminal coefficient must be finite')
    effective_reward = count_reward-q*barrier
    shifted_mu = mu-eta*q*sigma*sigma
    shift = q*(v+mu*time)-.5*eta*q*q*sigma*sigma*time
    if not all(math.isfinite(x) for x in (effective_reward, shifted_mu, shift)):
        raise ArithmeticError('Joint-risk range exceeded')
    count = count_ce(v, shifted_mu, sigma, barrier, time, effective_reward, eta,
                     tolerance=tolerance, max_terms=max_terms)
    return dict(lower=shift+count['lower'], upper=shift+count['upper'],
                estimate=shift+count['estimate'], terms=count['terms'],
                method=count['method'], transformed_count_reward=effective_reward,
                transformed_drift=shifted_mu, gaussian_shift=shift,
                truncation_gap_bound=count['truncation_gap_bound'],
                floating_point_enclosure=False, count_result=count)


def log_joint_density(n, y, v, mu, sigma, barrier, time):
    """Log density P(N=n,V in dy)/dy, independently in the original drift."""
    _validate(v, mu, sigma, barrier, time, 0., 0., 1e-11, 1)
    if time <= 0 or type(n) is not int or n < 0 or not math.isfinite(y):
        raise ValueError('Require time>0, integer n>=0 and finite y')
    if y >= barrier:
        return -math.inf
    variance = sigma*sigma*time
    if variance <= 0 or not math.isfinite(variance):
        raise ArithmeticError('Density variance range exceeded')
    x = y+n*barrier
    log_normal = -.5*math.log(2*math.pi*variance)-(x-v-mu*time)**2/(2*variance)
    upper_image = 2*((n+1)*barrier-v)*(y-barrier)/variance
    if n == 0 or y >= 0:
        return log_normal+math.log(-math.expm1(upper_image))
    lower_image = 2*(n*barrier-v)*y/variance
    difference = 2*barrier*(y-(n+1)*barrier+v)/variance
    return log_normal+lower_image+math.log(-math.expm1(difference))
