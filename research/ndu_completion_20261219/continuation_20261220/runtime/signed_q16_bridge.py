"""Encode four finite signed action values for the retained HIA choose ABI.

The host supplies values, known integer costs and an externally established
feasibility mask. This module implements only order-preserving translation and
one-sided Q16 quantization. It neither evaluates a critic nor runs a generator.
"""
from dataclasses import dataclass
from fractions import Fraction
import math
from typing import Sequence

SCALE = 1 << 16
U32_MAX = (1 << 32) - 1
QUANTUM = Fraction(1, SCALE)


def exact_value(value: int | float | Fraction) -> Fraction:
    """Preserve a finite float's exact binary value; do not decimal-round it."""
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    if type(value) is float and math.isfinite(value):
        return Fraction.from_float(value)
    raise ValueError("Action values must be finite int, float or Fraction")


@dataclass(frozen=True)
class EncodedMenu:
    budget: int
    allowed: int
    packed_words: tuple[int, int, int, int]
    feasible: tuple[int, ...]
    common_offset: Fraction | None
    original_values: tuple[Fraction, ...]
    reconstructed_values: tuple[Fraction | None, ...]

    def abi_arguments(self) -> tuple[int, ...]:
        return (self.budget, self.allowed, *self.packed_words)


def encode_signed_q16(
    budget: int,
    allowed: int,
    values: Sequence[int | float | Fraction],
    costs: Sequence[int],
) -> EncodedMenu:
    """Encode without saturation; reject spread beyond the u32 value field.

The native result 4 means the externally supplied mask/budget admits no action.
It must not be interpreted as permission to emit an incomplete result.
"""
    if type(budget) is not int or not 0 <= budget <= U32_MAX:
        raise ValueError("Budget must be u32")
    if type(allowed) is not int or not 0 <= allowed < 16:
        raise ValueError("Allowed mask must have exactly four usable bits")
    if len(values) != 4 or len(costs) != 4:
        raise ValueError("The native ABI requires four values and four costs")
    if any(type(cost) is not int or not 0 <= cost <= U32_MAX for cost in costs):
        raise ValueError("Every cost must be a known nonnegative u32 bound")
    original = tuple(exact_value(value) for value in values)
    feasible = tuple(i for i in range(4) if allowed & (1 << i) and costs[i] <= budget)
    offset = min((original[i] for i in feasible), default=None)
    words = list(costs)
    reconstructed: list[Fraction | None] = [None] * 4
    if offset is not None:
        for i in feasible:
            scaled = SCALE * (original[i] - offset)
            raw = scaled.numerator // scaled.denominator
            if not 0 <= raw <= U32_MAX:
                raise ValueError("Feasible value spread exceeds Q16/u32 range; no clipping")
            words[i] |= raw << 32
            reconstructed[i] = offset + Fraction(raw, SCALE)
    return EncodedMenu(budget, allowed, tuple(words), feasible, offset, original,
                       tuple(reconstructed))
