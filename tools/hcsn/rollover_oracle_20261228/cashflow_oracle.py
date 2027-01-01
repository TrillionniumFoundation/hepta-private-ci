"""Version 2: low-rate H-X boundary from bounded positive cash-flow integrals.

Frozen oracle.py is deliberately unchanged. This reference avoids c/q terms,
has a declared finite numerical profile, and rejects unresolved error budgets.
Admission uses a posteriori numerical estimates, not rigorous interval bounds.
"""
import math
import warnings

from scipy.integrate import IntegrationWarning, quad
from scipy.special import erfcx, log_ndtr

try:
    from .oracle import Parameters
except ImportError:
    from oracle import Parameters


class UnresolvedNumerics(ArithmeticError):
    """The requested accuracy or a numerical identity was not resolved."""


class OutsideProfile(ValueError):
    """The input lies outside this explicitly qualified numerical profile."""


# R11's original physical box, extended only in positive rate and liquidity.
LOWER = (1e-16, .01, .08, 0., 0., 0., .01, .5, 20.)
UPPER = (.15, .2, .8, 1., .6, .1, 20., 10., 100.)
EPS = math.ulp(1.0)


def _cash_integrals(p, tolerance):
    eta, gamma = p.roots
    a = p.mu / p.sigma**2
    z = (eta + gamma) / 2
    q, m = p.r + p.liquidity, p.maturity
    width = p.sigma * math.sqrt(m)

    def lifetime(t):
        return -math.expm1(-q * t) / q

    def density_u(u):
        # t=m*u^2 removes the first-passage density's integrable t^-1/2.
        # exp(r*t)*phi(z*s)=phi(a*s), avoiding an exponential overflow.
        s = width * u
        w = z * s
        mills = 1 - w * math.sqrt(math.pi / 2) * erfcx(w / math.sqrt(2))
        if not math.isfinite(mills) or mills <= 0:
            raise UnresolvedNumerics("positive Mills remainder unresolved")
        return 2 * width * math.exp(-.5 * (a * s)**2) / math.sqrt(2 * math.pi) * mills

    def survival_y(y):
        x = y / eta
        log_first = log_ndtr(x / width + a * width)
        log_second = -2 * a * x + log_ndtr(-x / width + a * width)
        gap = log_second - log_first
        if not math.isfinite(gap) or gap > 0:
            raise UnresolvedNumerics("survival log-difference lost its order")
        return math.exp(-y + log_first) * (-math.expm1(gap))

    def integrate(function, lo, hi):
        return quad(function, lo, hi, epsabs=tolerance, epsrel=tolerance, limit=200)

    with warnings.catch_warnings():
        warnings.simplefilter("error", IntegrationWarning)
        try:
            i_f, e_f = integrate(density_u, 0., 1.)
            i_g, e_g = integrate(lambda u: math.exp(-q * m * u * u) * density_u(u), 0., 1.)
            early, e_early = integrate(lambda u: lifetime(m * u * u) * density_u(u), 0., 1.)
            # Resolve both the exponential integration weight and a short-time
            # transition. All pieces integrate a nonnegative survival law.
            transition = max(0., -eta * p.mu * m)
            cuts = sorted({0., min(1., eta * width), min(1., transition + 8 * eta * width), 1.})
            pieces = [integrate(survival_y, lo, hi)
                      for lo, hi in zip(cuts, cuts[1:] + [math.inf])]
        except IntegrationWarning as exc:
            raise UnresolvedNumerics("adaptive integration did not converge") from exc
    i_s = math.fsum(value for value, _ in pieces) / eta
    e_s = math.fsum(error for _, error in pieces) / eta
    i_l = math.fsum((early, lifetime(m) * i_s))
    e_l = e_early + lifetime(m) * e_s
    rounding = 128 * EPS * max(1., 1 / eta)
    mass_error = abs(i_f + i_s - 1 / eta)
    if mass_error > 8 * (e_f + e_s) + rounding:
        raise UnresolvedNumerics("integrated first-passage/survival identity unresolved")
    if min(i_f, i_g, i_s, i_l) < 0 or i_g > i_f + e_f + e_g + rounding:
        raise UnresolvedNumerics("nonnegative discounted cash-flow identity unresolved")
    if i_l > lifetime(m) / eta + e_l + rounding:
        raise UnresolvedNumerics("bounded lifetime identity unresolved")
    return {"IF": i_f, "IG": i_g, "IS": i_s, "IL": i_l,
            "eF": e_f, "eG": e_g, "eL": e_l, "mass_error": mass_error}


def boundary(p, *, atol=1e-9, rtol=1e-10):
    """Return an admitted boundary or raise; q=0 and delta=0 are not admitted.

    r is in [1e-16,.15], liquidity in [0,.1], and other physical coordinates
    retain R11's finite box. This extends a separate reference implementation,
    not R11's public API. Error estimates include independent quadrature
    tolerances, cash-flow identities, and a floating-point roundoff allowance.
    """
    if not isinstance(p, Parameters):
        raise TypeError("expected the declared Parameters dataclass")
    values = tuple(getattr(p, name) for name in p.__dataclass_fields__)
    if any(not lo <= value <= hi for value, lo, hi in zip(values, LOWER, UPPER)):
        raise OutsideProfile("outside the low-rate cash-flow reference profile")
    if not (math.isfinite(atol) and math.isfinite(rtol)) or min(atol, rtol) < 0 or atol + rtol <= 0:
        raise ValueError("finite nonnegative tolerances with a positive budget required")
    eta, gamma = p.roots
    if min(eta, gamma) <= 0 or not math.isfinite(eta + gamma):
        raise UnresolvedNumerics("characteristic roots unresolved")
    q, m = p.r + p.liquidity, p.maturity
    c, principal, cost = p.coupon / m, p.principal / m, (1 - p.tax) * p.coupon
    discount = math.exp(-q * m)

    def evaluate(integrals):
        annuity = -math.expm1(-q * m) / eta + discount * integrals["IF"]
        terms = (cost / eta, principal * annuity, -c * integrals["IL"])
        numerator = math.fsum(terms)
        denominator = math.fsum((p.sigma**2 * (gamma + 1) / 2,
                                 p.alpha / m * integrals["IG"]))
        if min(numerator, denominator) <= 0 or not math.isfinite(numerator + denominator):
            raise ValueError("nonpositive boundary candidate")
        value = numerator / denominator
        e_n = abs(principal * discount) * integrals["eF"] + abs(c) * integrals["eL"]
        e_n += 128 * EPS * math.fsum(abs(term) for term in terms)
        e_d = p.alpha / m * integrals["eG"] + 128 * EPS * abs(denominator)
        if e_d >= denominator:
            raise UnresolvedNumerics("boundary denominator uncertainty unresolved")
        error = (e_n + abs(value) * e_d) / (denominator - e_d)
        return value, error

    coarse = _cash_integrals(p, 2e-12)
    fine = _cash_integrals(p, 2e-13)
    b0, error0 = evaluate(coarse)
    b, error = evaluate(fine)
    discrepancy = abs(b - b0)
    error = max(error, discrepancy, error0)
    budget = atol + rtol * abs(b)
    if not math.isfinite(error) or error > budget:
        raise UnresolvedNumerics(f"estimated boundary error {error:.6g} exceeds budget {budget:.6g}")
    flow = math.fsum(((p.delta + p.alpha / m) * b, -cost, -principal))
    scale = abs((p.delta + p.alpha / m) * b) + abs(cost) + abs(principal)
    margin = 128 * EPS * max(1., scale) + (p.delta + p.alpha / m) * error
    if flow >= -margin:
        raise ValueError("locally inadmissible or unresolved stopping boundary")
    return {"boundary": b, "accepted": True, "estimated_abs_error": error,
            "requested_error_budget": budget, "coarse_fine_discrepancy": discrepancy,
            "first_passage_integral": fine["IF"], "discounted_hit_integral": fine["IG"],
            "survival_integral": fine["IS"], "coupon_lifetime_integral": fine["IL"],
            "mass_identity_residual": fine["mass_error"], "boundary_cash_flow": flow,
            "error_interpretation": "A posteriori numerical admission; not a rigorous interval enclosure."}
