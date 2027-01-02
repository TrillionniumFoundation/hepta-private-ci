"""Bounded paired-utility numerical evidence; no observation or adoption authority."""
from dataclasses import dataclass
from fractions import Fraction

Q = 1 << 16
MAX_INVERSE_ALPHA = 1 << 20
BET_SHIFTS = (0, 1, 2, 3)


def _integer(value, lower, upper, name):
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError(f"{name} outside the frozen integer domain")


def inverse_error_budget(alpha_inverse, round_index, comparisons):
    """Allocate alpha/[t(t+1)K]; a persistent owner supplies each actual t."""
    _integer(alpha_inverse, 2, MAX_INVERSE_ALPHA, "global inverse alpha")
    _integer(round_index, 1, MAX_INVERSE_ALPHA, "round index")
    _integer(comparisons, 1, 64, "comparison count")
    inverse = alpha_inverse * round_index * (round_index + 1) * comparisons
    _integer(inverse, 2, MAX_INVERSE_ALPHA, "allocated inverse alpha")
    return inverse


def score_lower_q16(lower):
    """Quantize a genuine lower bound down; unresolved bounded outcomes use -1."""
    if not isinstance(lower, Fraction) or not -1 <= lower <= 1:
        raise ValueError("exact score lower bound in [-1, 1] required")
    scaled = lower * Q
    return scaled.numerator // scaled.denominator


def threshold_upper_q16(threshold):
    """Round required gain up to preserve the requested null hypothesis."""
    if not isinstance(threshold, Fraction) or not -1 <= threshold <= 1:
        raise ValueError("exact threshold in [-1, 1] required")
    scaled = threshold * Q
    return -(-scaled.numerator // scaled.denominator)


def step_q16(capitals, score_q16, threshold_q16, inverse_alpha):
    """Four lower-capital updates; all products are strictly below 2**59."""
    _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
    _integer(score_q16, -Q, Q, "score")
    _integer(threshold_q16, -Q, Q, "threshold")
    if not isinstance(capitals, tuple) or len(capitals) != 4:
        raise ValueError("four immutable capital coordinates required")
    cap = 4 * inverse_alpha * Q
    updated = []
    for shift, capital in zip(BET_SHIFTS, capitals, strict=True):
        _integer(capital, 0, cap, "capital")
        denominator = 1 << (17 + shift)
        numerator = denominator + score_q16 - threshold_q16
        updated.append(min(cap, (capital * numerator) // denominator))
    return tuple(updated)


@dataclass(frozen=True)
class FixedMixture:
    inverse_alpha: int
    threshold_q16: int
    capitals: tuple
    observations: int = 0
    crossed: bool = False

    @classmethod
    def start(cls, inverse_alpha, threshold_q16):
        _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
        _integer(threshold_q16, -Q, Q, "threshold")
        return cls(inverse_alpha, threshold_q16, (Q, Q, Q, Q))

    def advance(self, score_q16):
        _integer(self.observations, 0, (1 << 63) - 2, "observation count")
        if type(self.crossed) is not bool:
            raise ValueError("crossing state must be boolean")
        updated = step_q16(
            self.capitals, score_q16, self.threshold_q16, self.inverse_alpha
        )
        crossing = sum(updated) >= 4 * self.inverse_alpha * Q
        return FixedMixture(
            self.inverse_alpha, self.threshold_q16, updated,
            self.observations + 1, self.crossed or crossing,
        )


@dataclass(frozen=True)
class ExactMixture:
    """Uncapped, unrounded reference for a nonnegative test supermartingale."""
    inverse_alpha: int
    threshold: Fraction
    capitals: tuple
    observations: int = 0
    crossed: bool = False

    @classmethod
    def start(cls, inverse_alpha, threshold):
        _integer(inverse_alpha, 2, MAX_INVERSE_ALPHA, "inverse alpha")
        if not isinstance(threshold, Fraction) or not -1 <= threshold <= 1:
            raise ValueError("exact threshold in [-1, 1] required")
        return cls(inverse_alpha, threshold, (Fraction(1),) * 4)

    def advance(self, lower):
        if not isinstance(lower, Fraction) or not -1 <= lower <= 1:
            raise ValueError("exact score lower bound in [-1, 1] required")
        updated = tuple(
            capital * (1 + (lower - self.threshold) / (1 << (shift + 1)))
            for shift, capital in zip(BET_SHIFTS, self.capitals, strict=True)
        )
        return ExactMixture(
            self.inverse_alpha, self.threshold, updated,
            self.observations + 1,
            self.crossed or sum(updated) >= 4 * self.inverse_alpha,
        )


def evaluate_prefix(inverse_alpha, threshold, intervals):
    """Recompute a prefix in original order, retaining unresolved units.

    Rows are (original_unit_id, exact_lower, exact_upper). Recoveries replace
    the original row before recomputation; they never add an evaluation unit.
    String uniqueness does not establish causal/statistical independence.
    """
    frozen_threshold = threshold_upper_q16(threshold)
    state = FixedMixture.start(inverse_alpha, frozen_threshold)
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
        "capital_lower_q16": state.capitals,
        "capital_threshold_sum_q16": 4 * inverse_alpha * Q,
        "threshold_upper_q16": frozen_threshold,
        "observations": state.observations,
        "authorizes_adoption": False,
        "observation_identity_or_independence_verified": False,
        "native_hia_executed": False,
    }
