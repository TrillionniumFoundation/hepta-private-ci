"""Dirichlet finite-law confidence sets and reverse-KL entropic extrema.

Statistical and optimization statements concern real arithmetic. F64 outputs
have no directed-rounding guarantee; unsupported numerical ranges reject.
"""

from dataclasses import dataclass
import math

import numpy as np


def _counts(counts):
    values = list(counts)
    if not values or any(isinstance(x, (bool, np.bool_)) or
                         not isinstance(x, (int, np.integer)) or x < 0
                         for x in values):
        raise ValueError("declared support requires nonnegative integer counts")
    n = sum(map(int, values))
    if n < 1 or n > 2**52:
        raise ValueError("require 1 <= n <= 2**52; n=0 has an explicit full simplex")
    return np.asarray(values, dtype=float), n


def _prior(size, beta):
    prior = np.full(size, beta, dtype=float) if np.isscalar(beta) else np.asarray(beta, dtype=float)
    if prior.shape != (size,) or not np.isfinite(prior).all() or (prior <= 0).any():
        raise ValueError("a fixed positive Dirichlet prior is required")
    return prior


def _probability(values):
    p = np.asarray(values, dtype=float)
    if p.ndim != 1 or not len(p) or not np.isfinite(p).all() or (p < 0).any():
        raise ValueError("finite nonnegative probability vector required")
    total = float(p.sum())
    if not math.isclose(total, 1.0, rel_tol=0, abs_tol=1e-12):
        raise ValueError("probabilities must sum to one")
    return p / total


def _log_beta_ratio(counts, beta):
    prior = _prior(len(counts), beta)
    terms = [math.lgamma(float(x + b)) - math.lgamma(float(b))
             for x, b in zip(counts, prior)]
    terms += [math.lgamma(float(prior.sum())),
              -math.lgamma(float(counts.sum() + prior.sum()))]
    value = math.fsum(terms)
    if not math.isfinite(value):
        raise ArithmeticError("Dirichlet normalizer exceeds the numerical profile")
    return value


def log_mixture_e(counts, q, *, beta=0.5):
    counts, _ = _counts(counts)
    q = _probability(q)
    if len(q) != len(counts):
        raise ValueError("support size mismatch")
    seen = counts > 0
    if (q[seen] == 0).any():
        return math.inf
    return _log_beta_ratio(counts, beta) - math.fsum(
        float(k) * math.log(float(x)) for k, x in zip(counts[seen], q[seen]))


def dirichlet_kl_radius(counts, *, row_count, alpha, beta=0.5):
    counts, n = _counts(counts)
    if isinstance(row_count, bool) or not isinstance(row_count, int) or row_count < 1:
        raise ValueError("predeclared positive row_count required")
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must lie in (0,1)")
    log_mle = math.fsum(float(k) * math.log(float(k / n)) for k in counts[counts > 0])
    log_e_mle = _log_beta_ratio(counts, beta) - log_mle
    if log_e_mle > 1e-8:
        raise ArithmeticError("mixture exceeds maximum likelihood numerically")
    radius = (math.log(row_count) - math.log(alpha) - log_e_mle) / n
    if not math.isfinite(radius) or radius < 0:
        raise ArithmeticError("invalid numerical confidence radius")
    return radius


def reverse_kl(p, q):
    p, q = _probability(p), _probability(q)
    if p.shape != q.shape:
        raise ValueError("support size mismatch")
    seen = p > 0
    if (q[seen] == 0).any():
        return math.inf
    return max(0.0, math.fsum(float(a) * (math.log(float(a))-math.log(float(b)))
                             for a, b in zip(p[seen], q[seen])))


def _logsumexp(values):
    maximum = float(np.max(values))
    return maximum + math.log(float(np.exp(values - maximum).sum()))


def reverse_kl_maximum_law(p, payoff, radius):
    """Maximize q @ payoff subject to D(p||q)<=radius on the full simplex.

    A scalar dual root or an unseen-maximum boundary gives the real solution.
    The implementation checks feasibility but supplies no F64 error bound.
    """
    p = _probability(p)
    y = np.asarray(payoff, dtype=float)
    if y.shape != p.shape or not np.isfinite(y).all():
        raise ValueError("one finite payoff per declared atom required")
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("finite nonnegative reverse-KL radius required")
    span = float(y.max() - y.min())
    if not math.isfinite(span):
        raise ArithmeticError("payoff span exceeds the numerical profile")
    if radius == 0 or span == 0:
        return p.copy()
    seen = p > 0
    # Center at max-seen, not min-global: a large adverse unseen payoff must
    # not erase small but relevant differences between the observed payoffs.
    y = (y - y[seen].max()) / span
    ps, ys = p[seen], y[seen]
    top = float(ys.max())
    unseen = np.flatnonzero(~seen)
    unseen_best = int(unseen[np.argmax(y[unseen])]) if len(unseen) else None
    unseen_top = float(y[unseen_best]) if unseen_best is not None else -math.inf
    if np.all(ys == top) and unseen_top <= top:
        return p.copy()
    gaps = top - ys
    log_gaps = np.full_like(gaps, -math.inf)
    log_gaps[gaps > 0] = np.log(gaps[gaps > 0])
    log_ps = np.log(ps)

    def normalized_at(log_distance):
        # No reconstruction of nu=top+distance: that would lose sub-ULP gaps.
        # Common log(distance) is omitted when log1p is more accurate.
        log_h = (np.log1p(np.exp(log_gaps-log_distance))
                 if log_distance >= float(log_gaps.max())
                 else np.logaddexp(log_distance, log_gaps))
        tilted = float(ps @ log_h) - log_h
        if float(np.max(np.abs(tilted))) < .01:
            t = tilted
            remainder = t*t*(.5+t*(1/6+t*(1/24+t*(1/120+t*(1/720+t*(1/5040+t/40320))))))
            divergence = math.log1p(float(ps @ remainder))
        else:
            divergence = _logsumexp(log_ps + tilted)
        log_weights = log_ps - log_h
        weights = np.exp(log_weights - _logsumexp(log_weights))
        weights /= weights.sum()
        return max(0.0, divergence), weights

    q = np.zeros_like(p)
    if unseen_top > top:
        lower = math.log(unseen_top - top)
        critical, weights = normalized_at(lower)
        if radius >= critical:
            mass = math.exp(critical - radius)
            if mass == 0:
                raise ArithmeticError("seen mass underflow; no point-mass substitution")
            q[seen] = mass * weights
            q[unseen_best] = -math.expm1(critical - radius)
        else:
            q = None
    else:
        lower = min(0.0, float(log_gaps.max())) - 1.0
        step = 1.0
        for _ in range(32):
            if normalized_at(lower)[0] >= radius:
                break
            lower -= step
            step *= 2
        else:
            raise ArithmeticError("dual boundary cannot be resolved in this F64 profile")
        q = None
    if q is None:
        upper = max(0.0, lower)
        while normalized_at(upper)[0] > radius:
            upper += math.log(2)
            if upper > 350:
                raise ArithmeticError("dual range exhausted")
        for _ in range(100):
            middle = (lower + upper) / 2
            if middle == lower or middle == upper:
                break
            if normalized_at(middle)[0] > radius:
                lower = middle
            else:
                upper = middle
        q = np.zeros_like(p)
        q[seen] = normalized_at(upper)[1]
    q /= q.sum()
    if (q[seen] <= 0).any() or not np.isfinite(q).all():
        raise ArithmeticError("positive seen mass lost numerically")
    if reverse_kl(p, q) > radius + 1e-8 * max(1.0, radius):
        raise ArithmeticError("numerical KL feasibility check failed")
    return q


def entropic_value(q, payoff, eta):
    q = _probability(q)
    x = np.asarray(payoff, dtype=float)
    if x.shape != q.shape or not np.isfinite(x).all() or not math.isfinite(eta) or eta <= 0:
        raise ValueError("finite payoffs and a fixed positive eta required")
    active = q > 0
    anchor = float(x[active].min())
    scaled = eta * (x[active] - anchor)
    if not np.isfinite(scaled).all():
        raise ArithmeticError("risk-scaled payoff span exceeds the numerical profile")
    if x[active].max() > anchor and float(scaled.max()) < np.finfo(float).tiny:
        raise ArithmeticError("subnormal risk span cannot support division by eta")
    if float(scaled.max()) < .5:
        moment_increment=float(q[active] @ np.expm1(-scaled))
        if x[active].max() > anchor and abs(moment_increment) < np.finfo(float).tiny:
            raise ArithmeticError("weighted risk moment cannot support division by eta")
        value=anchor-math.log1p(moment_increment)/eta
    else:
        value=anchor-_logsumexp(np.log(q[active])-scaled)/eta
    if not math.isfinite(value):
        raise ArithmeticError("entropic value exceeds the numerical profile")
    return value


@dataclass(frozen=True)
class JointBounds:
    nominal: float
    lower: float
    upper: float
    radius: float
    lower_law: np.ndarray
    upper_law: np.ndarray


def dirichlet_joint_bounds(counts, payoff, *, eta, row_count, alpha, beta=0.5):
    observed, n = _counts(counts)
    p = observed / n
    nominal = entropic_value(p, payoff, eta)
    radius = dirichlet_kl_radius(counts, row_count=row_count, alpha=alpha, beta=beta)
    x = np.asarray(payoff, dtype=float)
    scaled = eta * (x - x.min())
    if not np.isfinite(scaled).all():
        raise ArithmeticError("risk-scaled payoff span exceeds the numerical profile")
    if x.max() > x.min() and float(scaled.max()) < np.finfo(float).tiny:
        raise ArithmeticError("subnormal risk span cannot support division by eta")
    if scaled.max() == 0:
        if x.max() != x.min():
            raise ArithmeticError("risk scaling underflow")
        lower_law = upper_law = p.copy()
    else:
        # expm1 resolves near-constant moments; exp retains small distinct
        # positive moments that expm1 would round together near minus one.
        if float(scaled.max()) > 700:
            raise ArithmeticError("exponential-moment range exceeds this F64 profile")
        moment = (np.expm1(-scaled) / -math.expm1(-float(scaled.max()))
                  if float(scaled.max()) < .5 else np.exp(-scaled))
        lower_law = reverse_kl_maximum_law(p, moment, radius)
        upper_law = reverse_kl_maximum_law(p, -moment, radius)
    return JointBounds(nominal, entropic_value(lower_law, x, eta),
                       entropic_value(upper_law, x, eta), radius, lower_law, upper_law)
