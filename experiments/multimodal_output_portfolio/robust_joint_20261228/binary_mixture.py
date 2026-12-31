"""Anytime two-atom joint-law confidence sets using a Beta mixture e-process."""

from dataclasses import dataclass
import math

from robust_joint import entropic_value


@dataclass(frozen=True)
class BinaryBounds:
    nominal: float
    lower: float
    upper: float
    probability_lower: float
    probability_upper: float
    n: int
    count_first: int


def mixture_probability_interval(counts, *, row_count, alpha, beta=0.5):
    """Outward bisection bracket; no directed-rounding guarantee is claimed."""
    if len(counts) != 2 or any(isinstance(v, bool) or not isinstance(v, int)
                               or v < 0 for v in counts):
        raise ValueError("exactly two nonnegative integer counts required")
    if isinstance(row_count, bool) or not isinstance(row_count, int) or row_count < 1:
        raise ValueError("row_count must be a positive integer")
    if not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("alpha must be in (0, 1)")
    if not math.isfinite(beta) or beta <= 0:
        raise ValueError("beta must be finite and positive")
    n, k = sum(counts), counts[0]
    if n < 1:
        raise ValueError("no empirical row; select an explicit fallback")
    log_beta = (math.lgamma(k+beta) + math.lgamma(n-k+beta)
                - math.lgamma(n+2*beta)
                - 2*math.lgamma(beta) + math.lgamma(2*beta))
    threshold = math.log(row_count / alpha)
    if k == 0:
        return 0.0, -math.expm1((log_beta-threshold)/n)
    if k == n:
        return math.exp((log_beta-threshold)/n), 1.0
    p_hat = k/n

    def log_e(p):
        if p <= 0 or p >= 1:
            return float("inf")
        return log_beta - k*math.log(p) - (n-k)*math.log1p(-p)

    left, right = 0.0, p_hat
    for _ in range(80):
        midpoint = (left+right)/2
        if log_e(midpoint) > threshold:
            left = midpoint
        else:
            right = midpoint
    lower = left
    left, right = p_hat, 1.0
    for _ in range(80):
        midpoint = (left+right)/2
        if log_e(midpoint) > threshold:
            right = midpoint
        else:
            left = midpoint
    return lower, right


def binary_joint_bounds(counts, payoffs, *, eta, row_count, alpha, beta=0.5):
    lower_p, upper_p = mixture_probability_interval(
        counts, row_count=row_count, alpha=alpha, beta=beta)
    if len(payoffs) != 2:
        raise ValueError("two declared joint-atom payoffs required")
    n = sum(counts)
    values = [entropic_value([p, 1-p], payoffs, eta) for p in [lower_p, upper_p]]
    return BinaryBounds(entropic_value([counts[0]/n, counts[1]/n], payoffs, eta),
                        min(values), max(values), lower_p, upper_p, n, counts[0])
