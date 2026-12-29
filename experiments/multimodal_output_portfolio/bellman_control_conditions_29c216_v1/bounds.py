"""Exact rational sufficient conditions for the declared real NDU map.

These predicates neither evaluate a neural model nor bound floating arithmetic.
"""
from dataclasses import dataclass
from fractions import Fraction as F


def rational(x):
    if isinstance(x, bool):
        raise ValueError("boolean is not a real bound")
    return F(x)


@dataclass(frozen=True)
class Domain:
    lower: F
    upper: F
    rho_min: F
    kappa_min: F
    amplitude_max: F

    def __post_init__(self):
        for key in self.__dataclass_fields__:
            object.__setattr__(self, key, rational(getattr(self, key)))
        if not (self.lower < self.upper and self.rho_min > 0
                and self.kappa_min >= 0 and self.amplitude_max >= 0):
            raise ValueError("invalid domain or coefficient bounds")

    @property
    def width(self):
        return self.upper - self.lower

    @property
    def beta(self):
        return 1 / (1 + self.rho_min)

    def standardized_margin(self):
        return 1 - 2 * self.amplitude_max * self.width

    def standardized_admitted(self):
        return self.standardized_margin() > 0

    def general_increment_margin(self, probability_low, probability_high,
                                 increment_span_squared_low):
        lo, hi, d2 = map(rational, (probability_low, probability_high,
                                    increment_span_squared_low))
        if not (0 < lo <= hi < 1 and d2 > 0):
            raise ValueError("strict probability interval and positive span required")
        return min(lo, 1-hi) - 2*self.amplitude_max*self.width/d2

    def fee_invariance_margin(self, fee_max):
        """Nonnegative means admitted under the stated monotonicity assumptions."""
        fee = rational(fee_max)
        if not (self.lower <= 0 <= self.upper and 0 <= fee <= -self.lower):
            raise ValueError("fee/domain outside this sufficient lower-end rule")
        endpoint = self.lower + fee
        return self.lower - ((1+self.rho_min)*endpoint
                             + self.kappa_min*endpoint**3)

    def residual_constants(self):
        b = self.beta
        return {"value_residual": 1/(1-b),
                "policy_residual": 2*b/(1-b)**2,
                "policy_greedy": 1/(1-b)}


def exact_increment_span_squared(minus_word, plus_word):
    """Use exact represented words, not a new rounded subtraction/square."""
    minus, plus = rational(minus_word), rational(plus_word)
    if plus <= minus:
        raise ValueError("ordered actual increment words required")
    return (plus-minus)**2
