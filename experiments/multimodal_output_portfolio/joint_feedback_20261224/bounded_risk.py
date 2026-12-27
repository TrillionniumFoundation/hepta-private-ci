"""Local second-order matches to a conditional entropic preference, with globally bounded slopes."""
import math
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from rebalance_price import RISK, transform, inverse
from resource_opt import require

PIVOT = .6
RATIOS = (2, 4, 8, 32)
PRIMARY = 4


def terms(ratio):
    require(ratio > 1., "finite curvature")
    return 2./(1.+ratio), 2.*ratio/(1.+ratio)


def bounds(ratio):
    lo, hi = terms(ratio)
    l, h = RISK
    return lo*math.exp(-h*PIVOT), hi*math.exp(-l*PIVOT)


def curve(y, p, ratio):
    """Return decreasing loss coordinate, magnitude of first derivative and second derivative."""
    a, b = RISK
    if ratio is None:
        q = (1.-p)*np.exp(-a*y)
        s = p*np.exp(-b*y)
        return q/a+s/b, q+s, a*q+b*s
    lo, hi = terms(ratio)
    loss = slope = curvature = 0.
    for m, eta in ((1.-p, a), (p, b)):
        speed = 4.*eta/(hi-lo)
        q = expit(speed*(PIVOT-y))
        smooth = (np.logaddexp(0., speed*(PIVOT-y))-math.log(2.))/speed
        w = m*math.exp(-eta*PIVOT)
        loss = loss+w*(1./eta+lo*(PIVOT-y)+(hi-lo)*smooth)
        slope = slope+w*(lo+(hi-lo)*q)
        curvature = curvature+w*(hi-lo)*speed*q*(1.-q)
    return loss, slope, curvature


def ce(moment, p, ratio):
    if ratio is None:
        return inverse(moment, p)
    extent = 2.+abs(moment-curve(PIVOT, p, ratio)[0])/bounds(ratio)[0]
    return float(brentq(lambda v: curve(v, p, ratio)[0]-moment, -extent, extent, xtol=1.e-13))


def compact(q, w, parent, ratio):
    """q is nonnegative, normalized separately for the derivative statistic."""
    a = np.bincount(parent, q.sum((1, 2)), minlength=len(w))
    a /= a.sum()
    factor = a/w
    rel = float(1./(a @ factor))
    record = dict(top=float(a.max()), effective=float(1./(a @ a)), relative=rel,
                  concentration=float(factor.max()))
    if ratio is not None:
        l, h = bounds(ratio)
        k = h/l
        cap = k*w/(1.+(k-1.)*w)
        floor = 4.*k/(1.+k)**2
        require((a-cap).max() < 1.e-11 and rel >= floor-1.e-11, "bounded leverage")
        record.update(maximum=float(cap.max()), minimum_relative=floor)
    return record
