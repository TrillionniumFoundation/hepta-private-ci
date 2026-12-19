"""Analytic physical-law VJP for frozen Brownian reset count CE.

The tail bounds control real-series truncation, not floating-point enclosure.
No derivative of an integer sampled count is used.
"""
import math
import numpy as np
from scipy.special import erfcx, log_ndtr, logsumexp
from renewal_risk import count_ce

PARAMETERS = ("voltage", "drift", "sigma", "barrier", "time")


def _log_positive_expm1(x):
    if x <= 0:
        raise ValueError("positive argument required")
    return x+math.log1p(-math.exp(-x)) if x > 50 else math.log(math.expm1(x))


def _signed(logs, coefficients):
    value, sign = logsumexp(np.asarray(logs), b=np.asarray(coefficients), return_sign=True)
    value, sign = float(value), float(sign)
    if math.isnan(value) or not math.isfinite(sign):
        raise ArithmeticError("signed derivative range")
    return sign, value


def hit_log_derivatives(distance, mu, sigma, time):
    """Signed-log H derivatives in distance, drift, sigma, time order."""
    if not all(math.isfinite(x) for x in (distance, mu, sigma, time)):
        raise ValueError("finite inputs required")
    if distance <= 0 or sigma <= 0 or time <= 0:
        raise ValueError("interior geometry required")
    scale = sigma*math.sqrt(time)
    z, w = (mu*time-distance)/scale, (-mu*time-distance)/scale
    log_phi = -.5*z*z-.5*math.log(2*math.pi)
    if w <= 0:
        log_image = -math.log(2.)-.5*z*z+math.log(float(erfcx(-w/math.sqrt(2))))
    else:
        log_image = 2*mu*distance/(sigma*sigma)+float(log_ndtr(w))
    if not all(math.isfinite(x) for x in (scale, z, w, log_phi, log_image)):
        raise ArithmeticError("first-passage derivative range")
    hd = _signed((log_phi, log_image), (-2/scale, 2*mu/(sigma*sigma)))
    hm = (1., math.log(2*distance/(sigma*sigma))+log_image)
    hs = _signed((log_phi, log_image),
                 (2*distance/(sigma*scale), -4*mu*distance/(sigma**3)))
    ht = (1., math.log(distance/(sigma*time**1.5))+log_phi)
    if hd[0] >= 0:
        raise ArithmeticError("distance derivative lost its strict negative sign")
    return hd, hm, hs, ht


def _tail_logs(k, v, mu, sigma, b, time, ell):
    n0 = k+1
    d0 = n0*b-v
    m = abs(mu)*time
    D0 = d0-m
    if D0 <= 0:
        return None
    scale = sigma*math.sqrt(time)
    variance = sigma*sigma*time
    logrho = ell-(b*D0+.5*b*b)/variance
    if not math.isfinite(logrho):
        raise ArithmeticError("tail ratio range")
    if logrho >= 0:
        return None
    logw = ell*(n0-1)-.5*math.log(2*math.pi)-D0*D0/(2*variance)
    logden = math.log(-math.expm1(logrho))
    logs0, logs1 = logw-logden, logw+logrho-2*logden
    logsn = float(np.logaddexp(math.log(n0)+logs0, logs1))
    logsd = float(np.logaddexp(math.log(d0)+logs0, math.log(b)+logs1))
    ad = 2/scale+2*abs(mu)*scale/(sigma*sigma*D0)
    am = 2*scale/(sigma*sigma)*(1+m/D0)
    bs, cs = 2/(sigma*scale), 4*abs(mu)*scale/(sigma**3)*(1+m/D0)
    bt = 1/(sigma*time**1.5)
    logs = [
        math.log(ad)+logs0, math.log(am)+logs0,
        float(np.logaddexp(math.log(bs)+logsd, math.log(cs)+logs0 if cs else -math.inf)),
        math.log(ad)+logsn, math.log(bt)+logsd,
    ]
    if not all(math.isfinite(x) for x in logs):
        raise ArithmeticError("tail logarithm range")
    return np.asarray(logs), dict(first_omitted=n0, D0=D0,
                                 log_rho=logrho, log_weight=logw)


def count_ce_vjp(v, mu, sigma, barrier, time, reward, eta, *,
                 tolerance=1e-10, value_tolerance=1e-13, max_terms=100000):
    """Return d CE_eta(reward*N)/d(v,mu,sigma,b,time), holding reward/eta fixed."""
    scalars = (v, mu, sigma, barrier, time, reward, eta, tolerance, value_tolerance)
    if not all(math.isfinite(float(x)) for x in scalars):
        raise ValueError("finite scalar inputs required")
    v, mu, sigma, barrier, time, reward, eta = map(float, scalars[:7])
    if barrier <= 0 or v >= barrier or sigma <= 0 or time <= 0 or eta < 0:
        raise ValueError("require b>0, v<b, sigma>0, time>0, eta>=0")
    if (not 0 < tolerance < 1e-2 or not 0 < value_tolerance < 1e-2
            or type(max_terms) is not int or max_terms < 1):
        raise ValueError("invalid truncation contract")
    value = count_ce(v, mu, sigma, barrier, time, reward, eta,
                     tolerance=value_tolerance, max_terms=max_terms)
    if reward == 0:
        return dict(parameters=PARAMETERS, gradient=[0.]*5,
                    abs_truncation_bound=[0.]*5, log_abs_truncation_bound=[None]*5,
                    derivative_terms=0, exact_fixed_zero_reward=True,
                    value_result=value, floating_point_enclosure=False,
                    derivative_kind="conditional_probability_law")
    ell = -eta*reward
    if not math.isfinite(ell) or (eta > 0 and ell == 0):
        raise ArithmeticError("risk product outside floating-point range")
    sign_factor = math.copysign(1., reward)
    if eta == 0:
        log_factor = math.log(abs(reward))
    elif ell > 0:
        log_factor = _log_positive_expm1(ell)-math.log(eta)
    else:
        log_factor = math.log(-math.expm1(ell))-math.log(eta)
    gap = max(float(value["truncation_gap_bound"]),
              float(value["upper"])-float(value["lower"]))
    if not math.isfinite(gap) or gap < 0:
        raise ArithmeticError("value interval range")
    normalizer_log = eta*float(value["estimate"])
    gap_product = eta*gap
    log_relative_error = _log_positive_expm1(gap_product) if gap_product > 0 else -math.inf
    target = math.log(tolerance)
    lists = [[] for _ in PARAMETERS]
    for n in range(1, max_terms+1):
        hd, hm, hs, ht = hit_log_derivatives(n*barrier-v, mu, sigma, time)
        terms = ((-hd[0], hd[1]), hm, hs,
                 (hd[0], hd[1]+math.log(n)), ht)
        for j, (sign, logarithm) in enumerate(terms):
            exponent = logarithm+ell*(n-1)+log_factor+normalizer_log
            if sign == 0:
                term = 0.
            elif exponent > math.log(np.finfo(float).max):
                raise ArithmeticError("normalized derivative term overflows F64")
            else:
                term = sign_factor*sign*math.exp(exponent)
            lists[j].append(term)
        tail = _tail_logs(n, v, mu, sigma, barrier, time, ell)
        if tail is None:
            continue
        log_bounds, tail_detail = tail
        gradient = np.asarray([math.fsum(row) for row in lists])
        if not np.all(np.isfinite(gradient)):
            raise ArithmeticError("derivative sum outside F64 range")
        first = log_factor+eta*float(value["upper"])+log_bounds
        second = np.asarray([
            math.log(abs(x))+log_relative_error if x != 0 else -math.inf
            for x in gradient
        ])
        error_logs = np.logaddexp(first, second)
        if np.all(error_logs <= target):
            bounds = [math.exp(float(x)) for x in error_logs]
            return dict(parameters=PARAMETERS, gradient=gradient.tolist(),
                        abs_truncation_bound=bounds,
                        log_abs_truncation_bound=error_logs.tolist(),
                        derivative_terms=n, value_result=value, tail_detail=tail_detail,
                        exact_fixed_zero_reward=False, floating_point_enclosure=False,
                        derivative_kind="conditional_probability_law",
                        sampled_count_pathwise_derivative=False,
                        fixed_reward=True, fixed_eta=True,
                        value_gap_used=gap, tolerance=tolerance,
                        value_tolerance=value_tolerance)
    raise RuntimeError("declared derivative term limit exhausted")
