"""Actual Brownian first-passage/reset count law and analytic distribution Jacobians.

The law is for one date from a fresh active initial state. It is not a
restartable scalar state or a solution for arbitrary moving boundaries.
"""
import math

import numpy as np
from scipy.special import erfcx, log_ndtr, logsumexp

COLUMNS = ("initial_distance", "reset_distance", "drift", "sigma",
           "refractory", "duration", "tilt")
LOWER = np.array([.125, .125, -1., .2, .05, 0., 0.])
UPPER = np.array([2., 2., 1., 1., 1., 32., 2.])
LOG_TWO_PI = math.log(2*math.pi)
TINY_REMAINING = 1e-12


def _inverse_mills(value):
    """phi(value)/Phi(value), avoiding subtraction of two large negative logs."""
    if value <= 0:
        return math.sqrt(2/math.pi)/float(erfcx(-value/math.sqrt(2)))
    return math.exp(-.5*value*value-.5*LOG_TWO_PI-float(log_ndtr(value)))


def _hit(x, mu, sigma, duration):
    """log F and analytic derivatives of log F in x,mu,sigma,duration.

    On the admitted global box, a positive remaining time <=1e-12 has
    F <= 2 exp(-1.9e9). Even the largest admitted count tilt cannot bring
    it into binary64 range. Such terms are explicitly treated as underflow.
    """
    if duration <= TINY_REMAINING:
        return -math.inf, np.zeros(4)
    root = math.sqrt(duration)
    a = -(x+mu*duration)/(sigma*root)
    c = -(x-mu*duration)/(sigma*root)
    log_b = -2*mu*x/(sigma*sigma)+float(log_ndtr(c))
    log_f = float(np.logaddexp(float(log_ndtr(a)), log_b))
    if log_f > 2e-12:
        raise ArithmeticError("First-passage probability exceeds one beyond roundoff")
    log_f = min(0., log_f)
    # exp(b)*phi(c)=phi(a), hence F=phi(a)*(1/M(a)+1/M(c)).
    # Work with Mills ratios directly: even log-CDF mixture weights can lose
    # log(2) when both log probabilities have magnitude around 1e20.
    ma, mc = _inverse_mills(a), _inverse_mills(c)
    smaller, larger = min(ma, mc), max(ma, mc)
    phi_over_f = smaller/(1+smaller/larger)
    b_over_f = ma/(ma+mc)
    derivative = np.array([
        -2*phi_over_f/(sigma*root)-2*mu*b_over_f/(sigma*sigma),
        -2*x*b_over_f/(sigma*sigma),
        2*x*phi_over_f/(sigma*sigma*root)+4*mu*x*b_over_f/(sigma**3),
        x*phi_over_f/(sigma*duration*root),
    ])
    return log_f, derivative


def evaluate(initial_distance, reset_distance, drift, sigma, refractory,
             duration, tilt):
    """Return [mean, second raw moment, log MGF] and a 3 x 7 Jacobian.

    The scalar risk uses its continuous eta=0 value, but this interface does
    not return a separate risk Jacobian. Gradients refer to the real-valued
    law, not the derivative of clipping or underflow in machine arithmetic.
    """
    supplied = (initial_distance, reset_distance, drift, sigma, refractory,
                duration, tilt)
    if any(isinstance(v, (bool, np.bool_)) for v in supplied):
        raise ValueError("Real scalars, not Boolean model constants, required")
    values = np.asarray(supplied, dtype=float)
    if values.shape != (7,) or not np.isfinite(values).all():
        raise ValueError("Seven finite scalar model constants required")
    if np.any(values < LOWER) or np.any(values > UPPER):
        raise ValueError("Outside the frozen model domain")
    x, reset, mu, sig, dead, date, eta = values
    # One spare zero tail covers binary64 rounding at an integer date/dead.
    count = math.floor(date/dead)+2
    logs, partials = [], []
    for j in range(count):
        log_f, d = _hit(x+j*reset, mu, sig, date-j*dead)
        logs.append(log_f)
        partials.append([d[0], j*d[0], d[1], d[2], -j*d[3], d[3]])
    logs, partials = np.asarray(logs), np.asarray(partials)
    tails = np.exp(logs)
    index = np.arange(count, dtype=float)
    tail_gradients = tails[:, None]*partials
    mean = math.fsum(tails)
    second = math.fsum((2*index+1)*tails)
    jacobian = np.zeros((3, 7))
    jacobian[0, :6] = np.array([math.fsum(tail_gradients[:, j]) for j in range(6)])
    jacobian[1, :6] = np.array([
        math.fsum((2*index+1)*tail_gradients[:, j]) for j in range(6)])
    if not np.isfinite(logs).any():
        log_mgf = 0.
    elif eta == 0:
        log_mgf = 0.
        jacobian[2, 6] = mean
    else:
        tilted_logs = logs+eta*index
        log_sum = float(logsumexp(tilted_logs))
        mixture = np.exp(tilted_logs-log_sum)
        log_increment = math.log(math.expm1(eta))+log_sum
        log_mgf = float(np.logaddexp(0., log_increment))
        weight = math.exp(log_increment-log_mgf)
        jacobian[2, :6] = weight*(mixture@partials)
        jacobian[2, 6] = (math.exp(log_sum+eta-log_mgf)
                          +weight*float(mixture@index))
    probabilities = np.r_[1., tails]-np.r_[tails, 0.]
    output = np.array([mean, second, log_mgf])
    if not np.isfinite(output).all() or not np.isfinite(jacobian).all():
        raise ArithmeticError("Nonfinite count output or analytic Jacobian")
    if np.min(probabilities) < -2e-12:
        raise ArithmeticError("Count tails are not ordered beyond roundoff")
    return {"value": output, "jacobian": jacobian, "columns": COLUMNS,
            "tails": tails, "probabilities": probabilities,
            "variance": second-mean*mean, "mean_density": jacobian[0, 5],
            "risk": mean if eta == 0 else log_mgf/eta,
            "maximum_possible_count": math.floor(date/dead)+1,
            "scope": "Single-date actual first-passage/reset law, not a Markov restart state"}


def long_time(initial_distance, reset_distance, drift, sigma, refractory):
    """Analytic regime diagnostic; no finite-time or random-seed experiment."""
    evaluate(initial_distance, reset_distance, drift, sigma, refractory, 0., 0.)
    if drift > 0:
        q0 = math.exp(-2*drift*initial_distance/(sigma*sigma))
        missing = -math.expm1(-2*drift*reset_distance/(sigma*sigma))
        return {"regime": "defective_cycles", "eventual_count_mean": q0/missing,
                "long_run_mean_rate": 0., "eventual_cessation_almost_sure": True}
    if drift < 0:
        return {"regime": "finite_mean_cycles", "eventual_count_mean": math.inf,
                "long_run_mean_rate": 1/(refractory+reset_distance/(-drift)),
                "eventual_cessation_almost_sure": False}
    return {"regime": "infinite_mean_cycles", "eventual_count_mean": math.inf,
            "long_run_mean_rate": 0., "eventual_cessation_almost_sure": False}
