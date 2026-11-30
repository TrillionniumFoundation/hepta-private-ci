"""Conditional first-arrival probabilities for two neurons with a common margin.

All margins below are log asset-to-barrier ratios. The scalar finite-window
channel is suitable for reuse as an analytic activation. The Gaussian wedge
series is a near-contact numerical reference, restricted to the domain below.
"""
from math import acos, erf, exp, expm1, fsum, isfinite, log, pi, sqrt
from scipy.special import gammaln, hyp1f1, log_ndtr, ndtr


def single_passage(x, mu, sigma, horizon):
    """Return P(hit by T), survival probability, and right margin derivative."""
    if not all(isfinite(a) for a in (x, mu, sigma, horizon)) or min(sigma, horizon) <= 0:
        raise ValueError("Finite arguments with positive volatility and horizon required")
    if x < 0:
        return 1.0, 0.0, 0.0
    width = sigma * sqrt(horizon)
    h1 = (-x - mu * horizon) / width
    h2 = (-x + mu * horizon) / width
    reflection = exp(-2*mu*x/sigma**2 + log_ndtr(h2))
    hit = ndtr(h1) + reflection
    # Compute survival directly in the log domain near the wall.
    log_left = float(log_ndtr(-h1))
    log_ratio = -2*mu*x/sigma**2 + float(log_ndtr(h2)) - log_left
    survival = -exp(log_left) * expm1(min(log_ratio, 0.0))
    # exp(-2 mu x/sigma^2) phi(h2) = phi(h1).
    derivative = -2*exp(-0.5*h1*h1)/(sqrt(2*pi)*width) - 2*mu*reflection/sigma**2
    if x == 0:
        return 1.0, 0.0, derivative
    return hit, survival, derivative


def independent_pair(x, mu, sigma, horizon):
    """Probability that at least one independent replica hits, and exact VJP factor."""
    f, survival, slope = single_passage(x, mu, sigma, horizon)
    return f*(1+survival), 2*survival*slope


def wedge_survival(a, rho, tol=2e-14):
    """P(neither hits), equal normalized margins a=x/(sigma sqrt(T)), zero drift.

    The kernel is evaluated close to contact where the Bessel-mode integral
    converges rapidly. Endpoints rho=1 and rho=-1 have exact 1-D reductions.
    """
    if not isfinite(a) or not isfinite(rho) or not -1 <= rho <= 1:
        raise ValueError("Finite normalized margin and correlation in [-1,1] required")
    if a <= 0:
        return 0.0
    if rho == 1:
        return erf(a/sqrt(2))
    if rho == -1:
        if a > 2:
            raise ValueError("Interval reference restricted to a <= 2")
        # Survival inside (-a,a) until time 1.
        return 4/pi*fsum((-1)**j*exp(-((2*j+1)*pi/a)**2/8)/(2*j+1) for j in range(30))
    alpha = acos(-rho)
    z = a*a/(1+rho)
    if z > 8:
        raise ValueError("Near-contact wedge reference requires a^2/(1+rho) <= 8")
    terms = []
    for j in range(128):
        n = 2*j+1
        order = n*pi/alpha
        factor = exp(0.5*order*log(z) + gammaln(1+0.5*order) - gammaln(1+order))
        term = (4/pi)*(-1)**j/n*factor*hyp1f1(0.5*order,1+order,-z)
        terms.append(term)
        if j and abs(term) <= tol*abs(terms[0]):
            return fsum(terms)
    raise ArithmeticError("Wedge mode sum did not converge in the reference domain")
