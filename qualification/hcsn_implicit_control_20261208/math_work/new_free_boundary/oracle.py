"""Independent continuous-process oracle based on killed Brownian moments.

No Lambert W, optimal-boundary source, or derivatives are imported. Arbitrary
threshold policies are priced from first-passage integrals and renewal.
"""
import math

import numpy as np
from scipy.integrate import quad
from scipy.special import ndtr


def single_cycle(state, boundary, drift, volatility, discount, reward_slope):
    gap = float(state-boundary)
    if gap <= 0:
        return 1., 0.
    sigma, mu, r, q = volatility, drift, discount, reward_slope
    weight = math.exp(-2*mu*gap/sigma**2)
    norm = math.sqrt(2*math.pi)

    def first_hit_integrand(t):
        if t == 0:
            return 0.
        log_value = (math.log(gap/sigma/norm)-1.5*math.log(t)
                     -(gap+mu*t)**2/(2*sigma*sigma*t)-r*t)
        return math.exp(log_value)

    def running_integrand(t):
        if t == 0:
            return q*state
        scale = sigma*math.sqrt(t)
        m1, m2 = gap+mu*t, -gap+mu*t
        z1, z2 = m1/scale, m2/scale
        p1, p2 = ndtr(z1), ndtr(z2)
        phi1, phi2 = math.exp(-z1*z1/2)/norm, math.exp(-z2*z2/2)/norm
        survival = p1-weight*p2
        alive_gap_moment = m1*p1+scale*phi1-weight*(m2*p2+scale*phi2)
        return q*math.exp(-r*t)*(boundary*survival+alive_gap_moment)

    hit, hit_error = quad(first_hit_integrand, 0., np.inf, epsabs=2e-11, epsrel=2e-11, limit=300)
    reward, reward_error = quad(running_integrand, 0., np.inf, epsabs=2e-10, epsrel=2e-11, limit=300)
    return hit, reward


def threshold_value(state, boundary, contract):
    p = contract
    delta = math.exp(-p.discount*p.delay)
    ha, aa = single_cycle(p.reset_level, boundary, p.drift, p.volatility, p.discount, p.reward_slope)
    denominator = 1-delta*ha
    if denominator <= 0:
        raise ValueError("Threshold policy is explosive or has no finite discounted renewal")
    reset_value = (-p.reset_cost+delta*aa)/denominator
    hx, ax = single_cycle(state, boundary, p.drift, p.volatility, p.discount, p.reward_slope)
    return {"value": ax+hx*reset_value, "discounted_events": hx/denominator,
            "reset_value": reset_value, "reset_hit": ha, "state_hit": hx,
            "reset_single_reward": aa, "state_single_reward": ax}
