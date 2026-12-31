"""Tighten paired NDU input differences using actual moment-difference bounds."""
from fractions import Fraction as F
from paired_value_gain import Interval, rational


def paired_phi_gain(mean_difference, variance_difference, *, magnitude, beta):
    """Enclose Delta mean - beta * Delta sqrt(1 + variance).

    Premises are actual differences of the two bounded outcome distributions.
    The caller must bind these to the complete policies and a common valid
    analysis event. Same-law paired covariance is one way to obtain them,
    but filling in nominal moments does not establish physical validity.
    Fees, clipped inverse transport, and additional root costs remain separate.
    """
    rational(magnitude)
    rational(beta)
    if magnitude <= 0 or beta < 0 or beta * magnitude > 1:
        raise ValueError("the frozen monotone NDU domain is required")
    mean = mean_difference.intersect(Interval(-magnitude, magnitude))
    variance_cap = magnitude * magnitude / 4
    change = variance_difference.intersect(Interval(-variance_cap, variance_cap))
    # Each variance <= M^2/4; sqrt(1+t) <= 1+t/2. The denominator
    # sqrt(1+v1)+sqrt(1+v0) is in [2, 2+M^2/4], including zero variance.
    denominator = Interval(F(2), 2 + variance_cap)
    ratios = (change.lo / denominator.lo, change.lo / denominator.hi,
              change.hi / denominator.lo, change.hi / denominator.hi)
    risk_change = Interval(beta * min(ratios), beta * max(ratios))
    return mean.subtract(risk_change)
