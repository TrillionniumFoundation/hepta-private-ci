"""Exact binary64 projection with a baseline-relative Bernoulli likelihood floor.

This numerical primitive has no model, task, checkpoint, or owner authority.
The interpretation uses the exact rational value of each supplied binary64 word.
"""
from dataclasses import dataclass

ONE_BITS = 0x3FF0000000000000
POLICY_LIMIT = (1 << 32) - 1


@dataclass(frozen=True)
class RetentionPolicy:
    numerator: int
    denominator: int

    def __post_init__(self):
        if (type(self.numerator) is not int or type(self.denominator) is not int
                or not 1 <= self.numerator <= self.denominator <= POLICY_LIMIT):
            raise ValueError("exact positive u32 ratio at most one")


@dataclass(frozen=True)
class Projection:
    baseline_bits: int
    candidate_bits: int
    probability_bits: int
    minimum_bits: int
    maximum_bits: int
    beta_numerator: int
    beta_denominator: int
    endpoint_comparisons: int

    def record(self):
        return dict(
            schema="hepta.bernoulli-retention-projection.v1",
            baseline_bits=f"{self.baseline_bits:016x}",
            candidate_bits=f"{self.candidate_bits:016x}",
            probability_bits=f"{self.probability_bits:016x}",
            minimum_bits=f"{self.minimum_bits:016x}",
            maximum_bits=f"{self.maximum_bits:016x}",
            beta=[str(self.beta_numerator), str(self.beta_denominator)],
            endpoint_comparisons=self.endpoint_comparisons,
            owner_adoption=False,
        )


def _ratio(bits):
    # Called only after the public domain checks, or with bounded search words.
    exponent = bits >> 52
    mantissa = bits & ((1 << 52) - 1)
    if exponent == 0:
        return mantissa, 1 << 1074
    return mantissa | (1 << 52), 1 << (1075 - exponent)


def _first_ge(numerator, denominator, baseline_bits):
    low, high, comparisons = 0, baseline_bits, 0
    while low < high:
        middle = (low + high) // 2
        n, d = _ratio(middle)
        comparisons += 1
        if n * denominator >= numerator * d:
            high = middle
        else:
            low = middle + 1
    return low, comparisons


def _last_le(numerator, denominator, baseline_bits):
    low, high, comparisons = baseline_bits, ONE_BITS, 0
    while low < high:
        middle = (low + high + 1) // 2
        n, d = _ratio(middle)
        comparisons += 1
        if n * denominator <= numerator * d:
            low = middle
        else:
            high = middle - 1
    return low, comparisons


def project_probability(baseline_bits, candidate_bits, policy):
    """Clamp to the maximal representable interval satisfying both likelihood floors.

    baseline is strictly inside (0,1); candidate may include positive zero or one.
    Negative zero, non-finite words, bools, floats, and policy subclasses are refused.
    """
    if type(policy) is not RetentionPolicy:
        raise ValueError("original RetentionPolicy type")
    # Recheck frozen fields: the primitive does not trust deserialization or callers.
    RetentionPolicy.__post_init__(policy)
    if type(baseline_bits) is not int or not 0 < baseline_bits < ONE_BITS:
        raise ValueError("strictly interior positive binary64 baseline")
    if type(candidate_bits) is not int or not 0 <= candidate_bits <= ONE_BITS:
        raise ValueError("canonical positive binary64 candidate in [0,1]")
    if policy.numerator == policy.denominator:
        minimum = maximum = baseline_bits
        comparisons = 0
    else:
        old_n, old_d = _ratio(baseline_bits)
        denominator = policy.denominator * old_d
        lower_n = policy.numerator * old_n
        upper_n = denominator - policy.numerator * (old_d - old_n)
        minimum, lower_count = _first_ge(lower_n, denominator, baseline_bits)
        maximum, upper_count = _last_le(upper_n, denominator, baseline_bits)
        comparisons = lower_count + upper_count
    if not 0 < minimum <= baseline_bits <= maximum < ONE_BITS:
        raise ArithmeticError("nonempty interior interval invariant")
    if comparisons > 124:
        raise ArithmeticError("bounded binary64 endpoint search")
    selected = min(max(candidate_bits, minimum), maximum)
    return Projection(
        baseline_bits, candidate_bits, selected, minimum, maximum,
        policy.numerator, policy.denominator, comparisons,
    )

