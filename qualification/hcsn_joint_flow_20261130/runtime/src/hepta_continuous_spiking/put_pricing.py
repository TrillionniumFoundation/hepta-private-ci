"""A perpetual American put with the same exercise boundary as a given equity."""
from dataclasses import replace
import math

import numpy as np


def decay_exponent(rate, payout, sigma):
    """Positive gamma such that the continuation value is proportional to V**(-gamma)."""
    if not all(math.isfinite(x) and x > 0 for x in (rate, payout, sigma)):
        raise ValueError("rate, payout and sigma must be finite and positive")
    variance = sigma*sigma
    drift = rate - payout - .5*variance
    speed = math.hypot(drift, sigma*math.sqrt(2*rate))
    return ((drift + speed)/variance if drift >= 0 else 2*rate/(speed - drift))


def strike_for_boundary(boundary, gamma):
    if not (math.isfinite(boundary) and boundary > 0 and math.isfinite(gamma) and gamma > 0):
        raise ValueError("boundary and decay exponent must be finite and positive")
    return boundary * (1 + 1/gamma)


def common_wall_put(log_margin, boundary, gamma):
    """Value in currency at x=log(V/B); the strike belongs to this issued contract."""
    strike_for_boundary(boundary, gamma)
    x = np.asarray(log_margin, dtype=np.float64)
    if not np.all(np.isfinite(x)):
        raise ValueError("log asset-to-boundary margin must be finite")
    # Clip only the inactive branches of np.where. The continuation expression
    # never evaluates exp(+huge), and the exercise expression is accurate at x=0.
    exercise = boundary*(1/gamma - np.expm1(np.minimum(x, 0.)))
    continuation = (boundary/gamma)*np.exp(-gamma*np.maximum(x, 0.))
    return np.where(x <= 0., exercise, continuation)


def endpoint_put_table(law, log_grid, prices_cls):
    """Fixed-coupon candidate contracts, varying principal exactly as #7284 does."""
    gamma = decay_exponent(law.r, law.payout, law.sigma)
    tables = []
    for factor in (.72, 1.28):
        quotes = prices_cls(replace(law, principal=law.principal*factor))
        tables.append(common_wall_put(log_grid, quotes.boundary, gamma))
    return np.stack(tables)
