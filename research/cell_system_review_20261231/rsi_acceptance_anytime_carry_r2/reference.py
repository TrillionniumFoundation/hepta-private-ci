"""Conservative carry-capital arithmetic for a fixed paired-utility comparison."""
from dataclasses import dataclass
from fractions import Fraction

Q = 1 << 16
MAX_INVERSE_ALPHA = 1 << 20
DENOMINATORS = tuple(1 << (17 + k) for k in range(4))
WEIGHTS = (8, 4, 2, 1)
INVALID = 1 << 62


def _integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name} outside the frozen integer domain")


def score_lower_q16(lower):
    if not isinstance(lower, Fraction) or not -1 <= lower <= 1:
        raise ValueError("exact score lower bound in [-1, 1] required")
    scaled = lower * Q
    return scaled.numerator // scaled.denominator


def threshold_upper_q16(threshold):
    if not isinstance(threshold, Fraction) or not -1 <= threshold <= 1:
        raise ValueError("exact threshold in [-1, 1] required")
    scaled = threshold * Q
    return -(-scaled.numerator // scaled.denominator)


def carry_step(scaled_capital, score_q16, threshold_q16, bet_index, inverse_alpha):
    """Return min(B, floor(S*n/d)) without forming the overflowing S*n."""
    _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
    _integer(bet_index, 0, 3, "bet index")
    _integer(score_q16, -Q, Q, "score")
    _integer(threshold_q16, -Q, Q, "threshold")
    denominator = DENOMINATORS[bet_index]
    bound = 4 * inverse_alpha * Q * denominator
    _integer(scaled_capital, 0, bound, "scaled capital")
    numerator = denominator + score_q16 - threshold_q16
    quotient, remainder = divmod(scaled_capital, denominator)
    return min(bound, quotient * numerator + (remainder * numerator) // denominator)


def crossed(scaled_capitals, inverse_alpha, already_crossed=False):
    """The sticky flag must come from the original verified comparison state."""
    _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
    if not isinstance(scaled_capitals, tuple) or len(scaled_capitals) != 4:
        raise ValueError("four immutable scaled coordinates required")
    if type(already_crossed) is not bool:
        raise ValueError("crossing state must be boolean")
    for capital, denominator in zip(scaled_capitals, DENOMINATORS, strict=True):
        _integer(capital, 0, 4 * inverse_alpha * Q * denominator, "scaled capital")
    total = sum(capital * weight for capital, weight
                in zip(scaled_capitals, WEIGHTS, strict=True))
    return already_crossed or total >= 4 * inverse_alpha * Q * (1 << 20)


def rsi_carry_step(scaled_capital, x_offset, delta_offset, bet_index, inverse_alpha):
    """Unsigned native ABI oracle: any invalid input returns 2**62."""
    try:
        _integer(x_offset, 0, 2 * Q, "score offset")
        _integer(delta_offset, 0, 2 * Q, "threshold offset")
        return carry_step(scaled_capital, x_offset - Q, delta_offset - Q,
                          bet_index, inverse_alpha)
    except ValueError:
        return INVALID


def rsi_carry_crossing(s0, s1, s2, s3, inverse_alpha, already_crossed):
    try:
        _integer(already_crossed, 0, 1, "crossing flag")
        return int(crossed((s0, s1, s2, s3), inverse_alpha, bool(already_crossed)))
    except ValueError:
        return INVALID


def exact_step(capitals, lower, threshold):
    """Uncapped, unrounded Fraction oracle; capitals are in unit scale."""
    if (not isinstance(capitals, tuple) or len(capitals) != 4
            or any(not isinstance(c, Fraction) or c < 0 for c in capitals)
            or not isinstance(lower, Fraction) or not -1 <= lower <= 1
            or not isinstance(threshold, Fraction) or not -1 <= threshold <= 1):
        raise ValueError("nonnegative exact capitals and bounded exact scores required")
    return tuple(c * (1 + (lower - threshold) / (1 << (k + 1)))
                 for k, c in enumerate(capitals))


@dataclass(frozen=True)
class CarryMixture:
    inverse_alpha: int
    threshold_q16: int
    scaled_capitals: tuple
    observations: int = 0
    crossed: bool = False

    @classmethod
    def start(cls, inverse_alpha, threshold_q16):
        _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
        _integer(threshold_q16, -Q, Q, "threshold")
        return cls(inverse_alpha, threshold_q16, tuple(Q * d for d in DENOMINATORS))

    def advance(self, score_q16):
        _integer(self.observations, 0, (1 << 63) - 2, "observation count")
        crossed(self.scaled_capitals, self.inverse_alpha, self.crossed)
        updated = tuple(carry_step(s, score_q16, self.threshold_q16, k,
                                   self.inverse_alpha)
                        for k, s in enumerate(self.scaled_capitals))
        return CarryMixture(self.inverse_alpha, self.threshold_q16, updated,
                            self.observations + 1,
                            crossed(updated, self.inverse_alpha, self.crossed))


def evaluate_prefix(inverse_alpha, threshold, intervals):
    """Recompute original rows; recovery replaces a row, never appends a sample.

    Rows are (original_unit_id, exact_lower, exact_upper). This function does
    not authenticate identities, intervals, costs or the conditional null.
    """
    state = CarryMixture.start(inverse_alpha, threshold_upper_q16(threshold))
    seen = set()
    for unit_id, lower, upper in intervals:
        if (not isinstance(unit_id, str) or not unit_id
                or len(unit_id.encode("utf-8")) > 256 or unit_id in seen):
            raise ValueError("unique bounded original unit identity required")
        if (not isinstance(lower, Fraction) or not isinstance(upper, Fraction)
                or not -1 <= lower <= upper <= 1):
            raise ValueError("valid exact outcome interval required")
        seen.add(unit_id)
        state = state.advance(score_lower_q16(lower))
    return {
        "numerical_crossing": state.crossed,
        "scaled_capitals": state.scaled_capitals,
        "capital_scale_denominators": tuple(Q * d for d in DENOMINATORS),
        "crossing_weights": WEIGHTS,
        "crossing_threshold": 4 * inverse_alpha * Q * (1 << 20),
        "threshold_upper_q16": state.threshold_q16,
        "observations": state.observations,
        "authorizes_adoption": False,
        "observation_identity_or_independence_verified": False,
        "native_hia_executed": False,
    }

