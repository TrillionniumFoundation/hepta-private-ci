"""Global inversion for two finite first-passage probabilities and two discounted event times."""
import numpy as np
from scipy.optimize import brentq
from scipy.special import log_ndtr

def first_passage(t, distance, drift):
    """P(hit 0 by time t) for distance + drift*t + unit Brownian motion."""
    t = np.asarray(t, dtype=float)
    root = np.sqrt(t)
    direct = log_ndtr((-distance - drift*t)/root)
    reflected = -2*distance*drift + log_ndtr((-distance + drift*t)/root)
    return np.exp(np.minimum(0.0, np.logaddexp(direct, reflected)))

def derivative(t, distance, drift):
    root = np.sqrt(t)
    arg = (-distance-drift*t)/root
    reflected = np.exp(-2*distance*drift + log_ndtr((-distance+drift*t)/root))
    return np.array([-2*np.exp(-arg**2/2)/(np.sqrt(2*np.pi)*root) - 2*drift*reflected,
                     -2*distance*reflected])

def invert_finite(t1, p1, t2, p2):
    if not (0<t1<t2 and 0<p1<p2<1):
        raise ValueError("Expected 0<t1<t2 and 0<p1<p2<1")
    ratio = t2/t1
    def implied_drift(x):
        limit = max(x, 1/x, 1.0)
        while first_passage(1, x, -limit) <= p1 or first_passage(1, x, limit) >= p1:
            limit *= 2
        return brentq(lambda w: first_passage(1, x, w)-p1, -limit, limit, xtol=1e-13)
    def last(x):
        return first_passage(ratio, x, implied_drift(x))-p2
    low, high = 1., 1.
    while last(low) >= 0:
        low /= 2
    while last(high) <= 0:
        high *= 2
    x = brentq(last, low, high, xtol=1e-13)
    return np.array([x*np.sqrt(t1), implied_drift(x)/np.sqrt(t1)])

def perpetual_discount(s, x, w):
    """E(exp(-s * T_hit)), zero on never-hit cases; stable for negative drift."""
    root = np.sqrt(w*w+2*s)
    exponent = w+root if w>=0 else 2*s/(root-w)
    return np.exp(-x*exponent)

def invert_discounts(s1, g1, s2, g2):
    if not (0<s1<s2 and 0<g2<g1<1):
        raise ValueError("Discounts and expectations must be strictly ordered and interior")
    k1, k2 = -np.log([g1,g2])
    slope = (s2/k2-s1/k1)/(k2-k1)
    if slope<=0:
        raise ValueError("Observations violate positive diffusion slope")
    x = np.sqrt(.5/slope)
    return np.array([x, x*(slope*k1-s1/k1)])
