"""Independent SciPy reference for a reset first-passage renewal neuron.

X_t=x+mu*t+sigma*W_t first hits zero. Each hit resets the distance to x,
then a deterministic refractory time r precedes the next excursion.
There is NO refractory interval before the first excursion. Positive
drift permits an infinite hitting time; the formulas keep that mass.

For a_n=n*x and s_n=T-(n-1)*r,
    M=E[N_T]=sum_{n=1}^{65} F(a_n,s_n),
    j=dM/dT=sum_{n=1}^{65} f(a_n,s_n).
F, f and all their derivatives are extended by zero to s_n<=0.
Registered domain: x,sigma,r in [1/8,2], mu in [-2,2], T in (0,8].
Term 65 is identically zero here. This is an exact finite-sum model,
not a truncated infinite series. No simulation, finite differences,
quadrature, or companion Torch implementation is used.

SciPy log_ndtr and erfcx (scaled complementary error function) evaluate
the scalar law. Mills ratios avoid exp(large)*normal_tail under negative
drift. A survival-probability branch avoids adding two near-one CDF
contributions. Signed log sums avoid 0*infinity in density derivatives
at extremely small positive times. All calculations remain floating
approximations: there is no outward interval or rigorous error bound.

Real-model facts, distinct from claims about rounded outputs:
dM/dmu<0 and dM/dT>0 for finite parameters and T>0; dM/dr<=0, strictly
negative precisely when T>r. Under analytic continuation to all real mu,
M tends to 0 as mu tends to +infinity, and to ceil(T/r) as mu tends to
-infinity. The latter counts STRICTLY positive s_n; at integer T/r it
is not floor(T/r)+1. These limits do not enlarge the API's drift domain.
For x,sigma>0 the zero extension at s=0 is C-infinity and flat, hence
r/T term-activation surfaces cause no finite-parameter kink. It is not
real analytic there. Neither dM/dsigma nor dj/dmu has a fixed sign.
Underflow may return signed zero for an analytically nonzero derivative.

No reference function is automatically evaluated on import.
"""


import math
from fractions import Fraction
from numbers import Real
from typing import Any

from scipy.special import erfcx, log_ndtr


MAX_TERMS = 65
PARAMETER_DOMAIN = {
    "x": (0.125, 2.0), "mu": (-2.0, 2.0), "sigma": (0.125, 2.0),
    "r": (0.125, 2.0), "T": (0.0, 8.0),  # T's left endpoint excluded
}
SCHEMA = "hepta.renewal-boundary.scipy-reference.v1"
PARAMETER_ORDER = ("x", "mu", "sigma", "r", "T")
_KERNEL_ORDER = ("a", "mu", "sigma", "s")
_LOG_TWO = math.log(2.0)
_LOG_FOUR = math.log(4.0)
_LOG_SQRT_TWO_PI = 0.5 * math.log(2.0 * math.pi)
_SQRT_PI_OVER_TWO = math.sqrt(math.pi / 2.0)
_INV_SQRT_TWO = 1.0 / math.sqrt(2.0)
_NEG_INF = -math.inf


def _scalar(name: str, value: Any) -> float:
    """Accept a finite real scalar, rounded once to binary64."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real scalar, not bool or an array")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _bounded(name: str, value: Any, lower: float, upper: float,
             *, open_lower: bool = False) -> float:
    result = _scalar(name, value)
    lower_ok = result > lower if open_lower else result >= lower
    if not lower_ok or result > upper:
        left = "(" if open_lower else "["
        raise ValueError(f"{name} must lie in {left}{lower}, {upper}]")
    return result


def _logsumexp(values: list[float]) -> float:
    if not values:
        return _NEG_INF
    high = max(values)
    if high == _NEG_INF:
        return _NEG_INF
    return high + math.log(math.fsum(math.exp(v-high) for v in values))


def _mills(t: float) -> float:
    """Phi(-t)/phi(t) for finite t>=0, without dividing two tiny values."""
    if t < 0.0 or not math.isfinite(t):
        raise ValueError("Mills-ratio argument must be finite and nonnegative")
    return _SQRT_PI_OVER_TWO * float(erfcx(t * _INV_SQRT_TWO))


def _signed_exp(log_magnitude: float, sign: int) -> float:
    return (math.copysign(math.exp(log_magnitude), float(sign))
            if sign else 0.0)


def _signed_logsum(terms: list[tuple[int, float]]) -> tuple[float, int, float]:
    """Return value, numerical sign, log(abs(value)) for signed log terms.

    Cancellation close to zero is not sign-certified. A nonzero sign can
    accompany a value underflowed to signed zero. Terms whose log already
    lies beyond binary64's finite range (-inf) carry no recoverable size.
    """
    pos = _logsumexp([v for sign, v in terms if sign > 0])
    neg = _logsumexp([v for sign, v in terms if sign < 0])
    if pos == neg:
        return 0.0, 0, _NEG_INF
    if pos > neg:
        sign, high, low = 1, pos, neg
    else:
        sign, high, low = -1, neg, pos
    log_abs = high + math.log(-math.expm1(low-high))
    return _signed_exp(log_abs, sign), sign, log_abs


def _zero_passage(a: float, mu: float, sigma: float, s: float) -> dict[str, Any]:
    result = {
        "a": a, "mu": mu, "sigma": sigma, "s": s, "active": False,
        "F": 0.0, "f": 0.0, "log_F": _NEG_INF, "log_f": _NEG_INF,
    }
    for prefix in ("", "density_"):
        result[prefix+"gradient"] = {key: 0.0 for key in _KERNEL_ORDER}
        result[prefix+"log_abs_gradient"] = {
            key: _NEG_INF for key in _KERNEL_ORDER
        }
        result[prefix+"gradient_sign"] = {key: 0 for key in _KERNEL_ORDER}
    return result


def first_passage(a: Real, mu: Real, sigma: Real, s: Real) -> dict[str, Any]:
    """CDF, density, and their explicit first derivatives.

    Envelope: a in [1/8,130], mu in [-2,2], sigma in [1/8,2], finite s<=8.
    Negative s is permitted for the smooth zero extension. The distance
    upper bound covers all n*x appearing in the fixed 65-term sum.

    For s>0, A=-(a+mu*s)/(sigma*sqrt(s)), B=(-a+mu*s)/(sigma*sqrt(s)),
    G=exp(-2*mu*a/sigma**2)*Phi(B), and F=Phi(A)+G. The identity
    phi(A)=exp(-2*mu*a/sigma**2)*phi(B) gives
        F_a = -2*phi(A)/(sigma*sqrt(s))-2*mu*G/sigma**2,
        F_mu = -2*a*G/sigma**2,
        F_sigma = 2*a*phi(A)/(sigma**2*sqrt(s))+4*mu*a*G/sigma**3,
        F_s = f.
    For density f=a/(sigma*sqrt(2*pi*s**3))*exp(-A**2/2),
        f_a = f*(1/a-(a+mu*s)/(sigma**2*s)),
        f_mu = -f*(a+mu*s)/sigma**2,
        f_sigma = f*(-1/sigma+(a+mu*s)**2/(sigma**3*s)),
        f_s = f*(-3/(2*s)+(a*a/(s*s)-mu*mu)/(2*sigma*sigma)).
    These identities are evaluated in log form where needed; the code
    does not form f times an overflowing reciprocal-time polynomial.

    gradient_sign and density_gradient_sign describe the evaluated
    analytic expressions, not a rigorous sign enclosure. They can be
    nonzero even when the corresponding value underflows to signed zero.
    """
    a = _bounded("a", a, 0.125, 130.0)
    mu = _bounded("mu", mu, -2.0, 2.0)
    sigma = _bounded("sigma", sigma, 0.125, 2.0)
    s = _scalar("s", s)
    if s > 8.0:
        raise ValueError("s must be <= 8")
    if s <= 0.0:
        return _zero_passage(a, mu, sigma, s)

    root_s = math.sqrt(s)
    log_s, log_a, log_sigma = math.log(s), math.log(a), math.log(sigma)
    denominator = sigma * root_s
    displacement = a + mu*s
    A = -displacement / denominator
    B = (-a + mu*s) / denominator
    # A remains finite even for the smallest positive binary64 s.
    # Its square may overflow: -inf is an admissible log-tail value.
    log_phi_A = (-0.5*A)*A - _LOG_SQRT_TWO_PI

    mills_B = None
    if B <= 0.0:
        mills_B = _mills(-B)
        log_G = log_phi_A + math.log(mills_B)
    else:
        # B>0 implies mu>0: the exponential multiplier cannot overflow.
        log_G = -2.0*mu*a/(sigma*sigma) + float(log_ndtr(B))

    if A > 0.0:
        # mu<0 and -B>A: 1-F=phi(A)*(R(A)-R(-B)).
        mills_A = _mills(A)
        if mills_B is None:
            raise ArithmeticError("inconsistent CDF branch")
        ratio = mills_B / mills_A
        if not 0.0 <= ratio < 1.0:
            raise ArithmeticError("Mills-ratio survival difference lost sign")
        log_survival = log_phi_A + math.log(mills_A) + math.log1p(-ratio)
        F = -math.expm1(log_survival)
        log_F = math.log1p(-math.exp(log_survival))
    else:
        log_F = _logsumexp([float(log_ndtr(A)), log_G])
        F = math.exp(log_F)

    log_f = log_a-log_sigma-1.5*log_s+log_phi_A
    f = math.exp(log_f)
    log_a_base = _LOG_TWO+log_phi_A-log_sigma-0.5*log_s
    log_sigma_base = log_a_base+log_a-log_sigma
    log_abs_mu = _LOG_TWO+log_a-2.0*log_sigma+log_G

    if mu < 0.0:
        # c*R(-B)<1; use a common prefactor instead of subtracting tails.
        if mills_B is None:
            raise ArithmeticError("negative-drift Mills ratio missing")
        c_times_R = (-mu)*root_s/sigma*mills_B
        if not 0.0 <= c_times_R < 1.0:
            raise ArithmeticError("distance derivative lost its negative sign")
        log_abs_a = log_a_base+math.log1p(-c_times_R)
        sigma_factor = 1.0-2.0*c_times_R
        sigma_sign = (sigma_factor > 0.0)-(sigma_factor < 0.0)
        log_abs_sigma = (
            log_sigma_base+math.log(abs(sigma_factor))
            if sigma_sign else _NEG_INF
        )
    else:
        a_terms, sigma_terms = [log_a_base], [log_sigma_base]
        if mu > 0.0:
            log_mu = math.log(mu)
            a_terms.append(_LOG_TWO+log_mu-2.0*log_sigma+log_G)
            sigma_terms.append(_LOG_FOUR+log_mu+log_a-3.0*log_sigma+log_G)
        log_abs_a = _logsumexp(a_terms)
        log_abs_sigma = _logsumexp(sigma_terms)
        sigma_sign = 1

    logs = {
        "a": log_abs_a, "mu": log_abs_mu,
        "sigma": log_abs_sigma, "s": log_f,
    }
    signs = {"a": -1, "mu": -1, "sigma": sigma_sign, "s": 1}
    gradient = {
        key: _signed_exp(log_value, signs[key]) for key, log_value in logs.items()
    }
    gradient["s"] = f

    # Density derivatives are sums of log-magnitude terms. In particular,
    # for subnormal s the 1/s and 1/s^2 factors are never formed.
    density_terms = {
        "a": [(1, log_f-log_a)],
        "mu": [],
        "sigma": [(-1, log_f-log_sigma)],
        "s": [
            (-1, log_f+math.log(1.5)-log_s),
            (1, log_f+2.0*log_a-_LOG_TWO-2.0*log_sigma-2.0*log_s),
        ],
    }
    if displacement != 0.0:
        log_displacement = math.log(abs(displacement))
        displacement_sign = 1 if displacement > 0.0 else -1
        density_terms["a"].append(
            (-displacement_sign, log_f+log_displacement-2.0*log_sigma-log_s)
        )
        density_terms["mu"].append(
            (-displacement_sign, log_f+log_displacement-2.0*log_sigma)
        )
        density_terms["sigma"].append(
            (1, log_f+2.0*log_displacement-3.0*log_sigma-log_s)
        )
    if mu != 0.0:
        density_terms["s"].append(
            (-1, log_f+2.0*math.log(abs(mu))-_LOG_TWO-2.0*log_sigma)
        )
    density_gradient, density_signs, density_logs = {}, {}, {}
    for key in _KERNEL_ORDER:
        value, sign, log_abs = _signed_logsum(density_terms[key])
        density_gradient[key], density_signs[key], density_logs[key] = (
            value, sign, log_abs
        )

    return {
        "a": a, "mu": mu, "sigma": sigma, "s": s, "active": True,
        "F": F, "f": f, "log_F": log_F, "log_f": log_f,
        "gradient": gradient, "log_abs_gradient": logs,
        "gradient_sign": signs,
        "density_gradient": density_gradient,
        "density_log_abs_gradient": density_logs,
        "density_gradient_sign": density_signs,
    }


def renewal(x: Real, mu: Real, sigma: Real, r: Real,
            T: Real) -> dict[str, Any]:
    """Finite renewal sum and explicit M, j, F1 parameter gradients.

    All gradient dictionaries use order (x,mu,sigma,r,T); F1 is the
    first-spike CDF. Its r derivative is zero because the first excursion
    has no refractory interval. All 65 term records are returned.

    Fraction arithmetic forms only the exact T-(n-1)*r clock for the
    already-rounded binary64 scalar inputs. Its sign is determined before
    conversion back to float, preventing rounded integer multiplication
    from misclassifying a term-activation boundary. Gaussian values are
    still ordinary SciPy floating evaluations. The a=n*x product is also
    an ordinary rounded binary64 multiplication.

    The reported derivatives are analytic real-model derivatives
    evaluated at numerical term arguments with exact integer chain
    factors n and n-1. They are not derivatives through Fraction or
    floating rounding. There is no claim that the actual rounded
    program is a globally differentiable map.

    Zero-log diagnostics are -inf Python floats. Strict-JSON callers
    must encode them explicitly, rather than write nonstandard tokens.
    """
    x = _bounded("x", x, 0.125, 2.0)
    mu = _bounded("mu", mu, -2.0, 2.0)
    sigma = _bounded("sigma", sigma, 0.125, 2.0)
    r = _bounded("r", r, 0.125, 2.0)
    T = _bounded("T", T, 0.0, 8.0, open_lower=True)
    exact_T, exact_r = Fraction.from_float(T), Fraction.from_float(r)
    terms: list[dict[str, Any]] = []
    for n in range(1, MAX_TERMS+1):
        exact_s = exact_T-(n-1)*exact_r
        s = float(exact_s)
        # A positive dyadic difference of binary64 inputs and an integer
        # multiple cannot be smaller than the least positive subnormal.
        if (exact_s > 0) != (s > 0.0):
            raise ArithmeticError("binary64 clock sign conversion failed")
        term = first_passage(n*x, mu, sigma, s)
        term["n"] = n
        term["clock_is_exact_zero"] = exact_s == 0
        terms.append(term)

    M = math.fsum(term["F"] for term in terms)
    j = math.fsum(term["f"] for term in terms)
    gradient = {
        "x": math.fsum(term["n"]*term["gradient"]["a"] for term in terms),
        "mu": math.fsum(term["gradient"]["mu"] for term in terms),
        "sigma": math.fsum(term["gradient"]["sigma"] for term in terms),
        "r": -math.fsum((term["n"]-1)*term["f"] for term in terms),
        "T": j,
    }
    j_gradient = {
        "x": math.fsum(
            term["n"]*term["density_gradient"]["a"] for term in terms
        ),
        "mu": math.fsum(term["density_gradient"]["mu"] for term in terms),
        "sigma": math.fsum(term["density_gradient"]["sigma"] for term in terms),
        "r": -math.fsum(
            (term["n"]-1)*term["density_gradient"]["s"] for term in terms
        ),
        "T": math.fsum(term["density_gradient"]["s"] for term in terms),
    }
    first = terms[0]
    first_gradient = {
        "x": first["gradient"]["a"], "mu": first["gradient"]["mu"],
        "sigma": first["gradient"]["sigma"], "r": 0.0, "T": first["f"],
    }
    return {
        "schema": SCHEMA,
        "parameters": {"x": x, "mu": mu, "sigma": sigma, "r": r, "T": T},
        "M": M, "j": j, "F1": first["F"],
        "gradient": gradient,
        "j_gradient": j_gradient,
        "F1_gradient": first_gradient,
        "gradient_order": list(PARAMETER_ORDER),
        "log_M": _logsumexp([term["log_F"] for term in terms]),
        "log_j": _logsumexp([term["log_f"] for term in terms]),
        "log_abs_dM_dmu": _logsumexp(
            [term["log_abs_gradient"]["mu"] for term in terms]
        ),
        "term_count": MAX_TERMS,
        "active_terms": sum(term["active"] for term in terms),
        "clock_convention": "exact binary64-input difference, then float",
        "derivative_convention": "analytic real-model first derivatives",
        "terms": terms,
    }
