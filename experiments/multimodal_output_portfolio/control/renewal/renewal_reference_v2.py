"""One-dimensional Brownian reset renewal, with frozen drift and volatility.

Version 2 changes only the floating-point Laplace exponent evaluation.
This is a reference law for a deliberately narrow model. It does not replace
the trained Hepta Core, model adaptation, or propagate a distribution by its
mean. The analytic tail bound excludes floating-point evaluation error.
"""
import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy.special import erfcx, log_ndtr


def _finite(*values: float) -> None:
    if not all(math.isfinite(float(x)) for x in values):
        raise ValueError("All scalar inputs must be finite")


def first_passage(distance: float, drift: float, sigma: float, time: float):
    """P(tau_distance <= time), survival, and reflection-image probability."""
    _finite(distance, drift, sigma, time)
    if distance <= 0 or sigma <= 0 or time < 0:
        raise ValueError("distance/sigma must be positive; time nonnegative")
    if time == 0:
        return 0.0, 1.0, 0.0
    scale = sigma * math.sqrt(time)
    z = (drift * time - distance) / scale
    rz = (-drift * time - distance) / scale
    if not math.isfinite(scale) or scale <= 0 or not math.isfinite(z + rz):
        raise ArithmeticError("Floating-point range exceeded")
    if rz <= 0:
        log_image = -math.log(2) - 0.5 * z * z + math.log(float(erfcx(-rz / math.sqrt(2))))
    else:
        log_image = 2 * drift * distance / sigma**2 + float(log_ndtr(rz))
    log_hit = min(0.0, float(np.logaddexp(float(log_ndtr(z)), log_image)))
    return math.exp(log_hit), -math.expm1(log_hit), math.exp(log_image)


def count_tail_log_bound(first_omitted_distance: float, drift: float,
                         sigma: float, barrier: float, time: float) -> float:
    """Log of a mathematical upper bound on the omitted count-mean series.

    If x > max(mu,0)t, reflection and a Gaussian Chernoff bound give
    H(x+jb,t) <= 2 exp(-(x+jb-max(mu,0)t)^2/(2 sigma^2 t)).
    Successive exponential terms have ratio at most exp(-a), with
    a = b(x-max(mu,0)t)/(sigma^2 t)+b^2/(2 sigma^2 t).
    An infinite result means this particular bound is not yet available.
    """
    _finite(first_omitted_distance, drift, sigma, barrier, time)
    if sigma <= 0 or barrier <= 0 or time < 0:
        raise ValueError("Invalid renewal geometry")
    if time == 0:
        return -math.inf
    variance = sigma * sigma * time
    r = first_omitted_distance - max(drift, 0.0) * time
    if r <= 0:
        return math.inf
    if variance <= 0 or not math.isfinite(variance):
        raise ArithmeticError("Floating-point range exceeded")
    a = barrier * r / variance + barrier * barrier / (2 * variance)
    if a <= 0 or not math.isfinite(a):
        raise ArithmeticError("Floating-point range exceeded")
    return math.log(2) - r * r / (2 * variance) - math.log(-math.expm1(-a))


@dataclass(frozen=True)
class RenewalMean:
    count_mean_partial: float
    count_tail_bound: float
    count_tail_log_bound: float
    terminal_mean_partial: float
    terminal_mean_absolute_tail_bound: float
    interval_end_reset_mean: float
    hit_probability: float
    terms: int
    floating_point_enclosure: bool = False

    def as_dict(self):
        return asdict(self)


def renewal_mean(voltage: float, drift: float, sigma: float, barrier: float,
                 time: float, *, tail_tolerance: float = 1e-12,
                 max_terms: int = 100000) -> RenewalMean:
    """Exact-law series for instantaneous resets to zero, truncated explicitly.

    Starting voltage must be below the positive barrier. Every interval uses
    the same mu/sigma. The N-th crossing of the reset process has the law of
    the original drifted Brownian motion hitting b-v+(N-1)b.
    """
    _finite(voltage, drift, sigma, barrier, time, tail_tolerance)
    if barrier <= 0 or voltage >= barrier or sigma <= 0 or time < 0:
        raise ValueError("Require b>0, v<b, sigma>0, time>=0")
    if not 0 < tail_tolerance < 1 or not isinstance(max_terms, int) or max_terms < 1:
        raise ValueError("Invalid truncation contract")
    if time == 0:
        return RenewalMean(0.0, 0.0, -math.inf, voltage, 0.0, voltage, 0.0, 0)
    d = barrier - voltage
    hit, survive, image = first_passage(d, drift, sigma, time)
    killed_mean = (voltage + drift * time) * survive - 2 * d * image
    probabilities = []
    log_target = math.log(tail_tolerance)
    for n in range(1, max_terms + 1):
        probabilities.append(first_passage(d + (n - 1) * barrier, drift, sigma, time)[0])
        log_bound = count_tail_log_bound(d + n * barrier, drift, sigma, barrier, time)
        if log_bound <= log_target:
            expected = math.fsum(probabilities)
            bound = math.exp(log_bound)
            return RenewalMean(expected, bound, log_bound,
                voltage + drift * time - barrier * expected,
                barrier * bound, killed_mean, hit, n)
    raise RuntimeError("Declared count-series term limit exhausted")


def count_mean_laplace(voltage: float, drift: float, sigma: float,
                       barrier: float, discount: float) -> float:
    """Integral_0^infty exp(-s t) E[N_t] dt via the renewal transform."""
    _finite(voltage, drift, sigma, barrier, discount)
    if barrier <= 0 or voltage >= barrier or sigma <= 0 or discount <= 0:
        raise ValueError("Invalid Laplace contract")
    # Rationalized exponent avoids cancellation for positive drift.
    root = math.sqrt(drift * drift + 2 * sigma * sigma * discount)
    # v2: rationalization is stable for nonnegative drift only.
    # Negative drift uses a same-sign subtraction, avoiding mu + root cancellation.
    exponent = (-2 * discount / (drift + root) if drift >= 0
                else (drift - root) / (sigma * sigma))
    return math.exp(exponent * (barrier - voltage)) / (discount * -math.expm1(exponent * barrier))


def sample_count(n: int, seed: int, voltage: float, drift: float, sigma: float,
                 barrier: float, time: float, *, max_events: int = 100000) -> np.ndarray:
    """Independent exact-waiting-time simulation; no Euler path discretization.

    Positive drift uses Wald first-passage draws, zero drift a Levy transform,
    and negative drift the defective mass times the conditional positive-drift
    hitting law. This samples spike counts only, not the terminal voltage.
    """
    _finite(voltage, drift, sigma, barrier, time)
    if not isinstance(n, int) or n <= 0 or barrier <= 0 or voltage >= barrier or sigma <= 0 or time < 0:
        raise ValueError("Invalid simulation contract")
    if not isinstance(max_events, int) or max_events < 1:
        raise ValueError("Invalid event budget")
    rng = np.random.default_rng(seed)
    counts = np.zeros(n, dtype=np.int64)
    elapsed = np.zeros(n, dtype=np.float64)
    active = np.arange(n)
    distance = barrier - voltage
    for _ in range(max_events):
        if not len(active):
            return counts
        if drift == 0:
            normal = rng.standard_normal(len(active))
            with np.errstate(divide="ignore"):
                waiting = (distance / (sigma * normal))**2
        else:
            waiting = rng.wald(distance / abs(drift), distance * distance / (sigma * sigma), len(active))
            if drift < 0:
                probability = math.exp(2 * drift * distance / (sigma * sigma))
                waiting[rng.random(len(active)) >= probability] = math.inf
        elapsed[active] += waiting
        active = active[elapsed[active] <= time]
        counts[active] += 1
        distance = barrier
    if not len(active):
        return counts
    raise RuntimeError("Declared simulation event budget exhausted")


def count_certainty_equivalent(voltage: float, drift: float, sigma: float,
                               barrier: float, time: float, reward: float,
                               eta: float, *, tail_tolerance: float = 1e-12):
    """Entropic CE of nonnegative reward per spike, under the full count law.

    The interval controls only analytic series truncation. It does not claim
    outward-rounded floating-point enclosure or a learned semantic reward.
    """
    _finite(reward, eta)
    if reward < 0 or eta < 0:
        raise ValueError("This PGF contract requires reward>=0 and eta>=0")
    result = renewal_mean(voltage, drift, sigma, barrier, time,
                          tail_tolerance=tail_tolerance)
    if eta == 0:
        lower = reward * result.count_mean_partial
        return dict(lower=lower, upper=lower + reward * result.count_tail_bound,
                    terms=result.terms, floating_point_enclosure=False)
    if reward == 0 or time == 0:
        return dict(lower=0.0, upper=0.0, terms=result.terms,
                    floating_point_enclosure=False)
    attenuation = -math.expm1(-eta * reward)
    series = math.fsum(math.exp(-eta * reward * (n - 1)) *
                      first_passage(barrier - voltage + (n - 1) * barrier,
                                    drift, sigma, time)[0]
                      for n in range(1, result.terms + 1))
    upper_pgf = 1.0 - attenuation * series
    pgf_tail = attenuation * math.exp(-eta * reward * result.terms) * result.count_tail_bound
    lower_pgf = upper_pgf - pgf_tail
    if not 0 < lower_pgf <= upper_pgf <= 1:
        raise ArithmeticError("PGF evaluation needs more numerical precision")
    return dict(lower=-math.log(upper_pgf) / eta,
                upper=-math.log(lower_pgf) / eta,
                pgf_upper=upper_pgf, pgf_lower=lower_pgf,
                terms=result.terms, floating_point_enclosure=False)
