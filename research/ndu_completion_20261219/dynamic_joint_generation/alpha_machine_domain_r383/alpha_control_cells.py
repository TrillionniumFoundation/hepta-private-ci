"""SOURCE_ONLY: exact RNE geometry for the unchanged two-allocation entry.

This module does not call float(), Torch, log, softmax, risk, H, or a provider.
It does not decide numerical admission. Runtime conversion and determinism
must be bound separately before using a cell as a machine-equivalence class.
"""
from dataclasses import dataclass
from fractions import Fraction as Q

INPUT_BITS = 2048
WORK_BITS = 4096
MAX_ROUND_STEPS = 62
ONE_WORD = 0x3FF0000000000000
MANTISSA_MASK = (1 << 52) - 1


class CellRefusal(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise CellRefusal(message)


def rational(value, external=False):
    need(type(value) is Q, "exact Fraction required")
    cap = INPUT_BITS if external else WORK_BITS
    need(max(abs(value.numerator).bit_length(),
             value.denominator.bit_length()) <= cap, "rational bit budget")
    return value


def in_unit(value, external=False):
    rational(value, external)
    need(0 <= value <= 1, "allocation outside [0,1]")
    return value


def word_value(word):
    need(type(word) is int and 0 <= word <= ONE_WORD, "unit binary64 word")
    exponent, fraction = word >> 52, word & MANTISSA_MASK
    if exponent == 0:
        result = Q(fraction, 1 << 1074)
    else:
        result = Q((1 << 52) + fraction, 1 << (1075 - exponent))
    return in_unit(result)


def fraction_record(value):
    rational(value)
    return {"numerator": str(value.numerator),
            "denominator": str(value.denominator)}


@dataclass(frozen=True)
class Interval:
    lower: Q
    upper: Q
    lower_closed: bool
    upper_closed: bool

    def __post_init__(self):
        in_unit(self.lower)
        in_unit(self.upper)
        need(type(self.lower_closed) is bool
             and type(self.upper_closed) is bool, "exact endpoint flags")
        need(self.lower < self.upper or
             (self.lower == self.upper and self.lower_closed
              and self.upper_closed), "nonempty interval required")

    def contains(self, value):
        in_unit(value)
        return ((value > self.lower or
                 (self.lower_closed and value == self.lower))
                and (value < self.upper or
                     (self.upper_closed and value == self.upper)))

    def as_record(self):
        return {"lower": fraction_record(self.lower),
                "upper": fraction_record(self.upper),
                "lower_closed": self.lower_closed,
                "upper_closed": self.upper_closed}


def word_cell(word):
    center = word_value(word)
    even = (word & 1) == 0
    lower = Q(0) if word == 0 else (word_value(word - 1) + center) / 2
    upper = Q(1) if word == ONE_WORD else (center + word_value(word + 1)) / 2
    return Interval(rational(lower), rational(upper),
                    True if word == 0 else even,
                    True if word == ONE_WORD else even)


def reflect(cell):
    need(type(cell) is Interval, "exact interval required")
    return Interval(rational(1 - cell.upper), rational(1 - cell.lower),
                    cell.upper_closed, cell.lower_closed)


def intersection(left, right):
    need(type(left) is Interval and type(right) is Interval,
         "exact interval pair required")
    lower, upper = max(left.lower, right.lower), min(left.upper, right.upper)
    if lower > upper:
        return None
    lower_closed = ((lower != left.lower or left.lower_closed)
                    and (lower != right.lower or right.lower_closed))
    upper_closed = ((upper != left.upper or left.upper_closed)
                    and (upper != right.upper or right.upper_closed))
    if lower == upper and not (lower_closed and upper_closed):
        return None
    return Interval(lower, upper, lower_closed, upper_closed)


def interior_pair_cell(first_word, second_word):
    cell = intersection(word_cell(first_word), reflect(word_cell(second_word)))
    return None if cell is None else intersection(
        cell, Interval(Q(0), Q(1), False, False))


def round_unit(value, journal):
    in_unit(value, external=True)
    need(type(journal) is dict, "mutable retention journal required")
    journal["rounds_started"] += 1
    rows = []
    journal["rounds"].append({"input": fraction_record(value), "steps": rows})
    low, high = 0, ONE_WORD
    while low < high:
        need(len(rows) < MAX_ROUND_STEPS, "word bisection budget")
        middle = (low + high + 1) // 2
        center = word_value(middle)
        below = center <= value
        rows.append({"low_word": str(low), "high_word": str(high),
                     "middle_word": str(middle),
                     "middle_value": fraction_record(center),
                     "middle_not_above_input": below})
        journal["word_bisection_steps"] += 1
        if below:
            low = middle
        else:
            high = middle - 1
    floor_word = low
    floor_value = word_value(floor_word)
    if value == floor_value or floor_word == ONE_WORD:
        chosen = floor_word
        relation = "EXACT_WORD"
    else:
        midpoint = rational((floor_value + word_value(floor_word + 1)) / 2)
        if value < midpoint:
            chosen, relation = floor_word, "BELOW_MIDPOINT"
        elif value > midpoint:
            chosen, relation = floor_word + 1, "ABOVE_MIDPOINT"
        else:
            chosen = floor_word if (floor_word & 1) == 0 else floor_word + 1
            relation = "TIE_TO_EVEN"
    need(word_cell(chosen).contains(value), "rounding/cell inconsistency")
    journal["rounds"][-1].update(
        chosen_word=str(chosen), chosen_hex=f"{chosen:016x}",
        relation=relation, status="COMPLETE")
    journal["rounds_completed"] += 1
    return chosen


def control_cell(value, journal):
    """Return only exact cell geometry, preserving the full attempted prefix."""
    need(type(journal) is dict and not journal, "fresh empty journal required")
    journal.update(status="STARTED", rounds_started=0, rounds_completed=0,
                   word_bisection_steps=0, rounds=[], first_error=None,
                   model_calls=0, risk_calls=0, H_calls=0,
                   float_log_softmax_calls=0)
    try:
        value = in_unit(value, external=True)
        complement = in_unit(1 - value, external=True)
        first = round_unit(value, journal)
        second = round_unit(complement, journal)
        zero_flags = (value == 0, complement == 0)
        if zero_flags[0] or zero_flags[1]:
            cell = Interval(value, value, True, True)
        else:
            cell = interior_pair_cell(first, second)
            need(cell is not None, "empty independently rounded pair cell")
        need(cell.contains(value), "input absent from its control cell")
        representative = rational((cell.lower + cell.upper) / 2, external=True)
        need(cell.contains(representative), "representative absent from cell")
        result = {
            "status": "EXACT_RNE_GEOMETRY_ONLY",
            "first_word_hex": f"{first:016x}",
            "second_word_hex": f"{second:016x}",
            "first_word_value": fraction_record(word_value(first)),
            "second_word_value": fraction_record(word_value(second)),
            "exact_zero_flags": list(zero_flags),
            "cell": cell.as_record(),
            "representative": fraction_record(representative),
            "original_logit_absolute_limit": 32,
            "runtime_RNE_and_determinism_contract_required": True,
            "actual_numerical_admission_established": False,
            "original_model_evaluated": False,
            "strict_risk_H_value_established": False,
            "resource_readiness_established": False,
        }
        journal["status"] = "COMPLETE_GEOMETRY_ONLY"
        return result
    except BaseException as error:
        journal["status"] = "FAILED"
        journal["first_error"] = {"type": type(error).__name__,
                                  "message": str(error)}
        raise
