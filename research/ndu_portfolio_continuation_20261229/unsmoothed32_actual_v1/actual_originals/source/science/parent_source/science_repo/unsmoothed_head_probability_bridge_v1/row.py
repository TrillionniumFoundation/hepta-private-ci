"""Exact normalization and stable largest remainders; no added smoothing."""
from dataclasses import dataclass
from fractions import Fraction
from .work import BridgeError

DENOMINATOR = 1 << 24
MINIMUM_COUNT = 2340
INPUT_GATE_DENOMINATOR = 7168
OUTPUT_FLOOR = Fraction(585, 1 << 22)
ONE_WORD = 0x3FF0000000000000
HEX = frozenset("0123456789abcdef")


@dataclass(frozen=True)
class QuantizedRow:
    source_words: tuple
    exact_source_sum: Fraction
    source_common_units_sum: int
    counts: tuple
    probabilities: tuple
    remainder_increments: int
    work_items: tuple

    def record(self):
        ratio = lambda v: (str(v.numerator), str(v.denominator))
        length = len(self.counts)
        return dict(schema="unsmoothed-head-probability-row.v1",
            label_axis="complete input order; labels are external task data",
            source_binary64_words=self.source_words,
            source_common_units_sum=str(self.source_common_units_sum),
            common_unit_exponent=-1074, exact_source_sum=ratio(self.exact_source_sum),
            normalized_input_gate=("1", "7168"), uniform_alpha=("0", "1"),
            probability_floor=("585", "4194304"), counts=self.counts,
            denominator=DENOMINATOR, probabilities=tuple(ratio(v) for v in self.probabilities),
            remainder_increments=self.remainder_increments,
            remainder_tie_rule="descending exact remainder; lower input index first",
            probability_error_inf_bound=("1", str(DENOMINATOR)),
            probability_error_l1_bound=ratio(Fraction(length, DENOMINATOR)),
            probability_error_tv_bound=ratio(Fraction(length, 2 * DENOMINATOR)),
            mixture_log_error_bound=("1", "2340"),
            error_comparison="exactly normalized source words; no uniform mixture",
            work=dict(self.work_items), source_authentication=False,
            producer_error_bound=None, ideal_head_error_bound=None,
            natural_calibration_error_bound=None, execution_permission="DENY_ALL")


def _decode(word, meter):
    meter.take("word_decode")
    if (type(word) is not str or len(word) != 16
            or any(c not in HEX for c in word)):
        raise BridgeError("WORD_FORMAT")
    meter.active["source_words_seen"].append(word)
    raw = int(word, 16)
    if raw >> 63 or raw > ONE_WORD:
        raise BridgeError("WORD_DOMAIN")
    exponent, fraction = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    value = fraction if exponent == 0 else ((1 << 52) + fraction) << (exponent - 1)
    value = meter.bound(value)
    meter.active["words_decoded"] += 1
    return value


def _order(remainders, meter):
    length = len(remainders)
    order, width = list(range(length)), 1
    while width < length:
        merged = []
        for start in range(0, length, 2 * width):
            meter.check("merge_block")
            left, right = start, min(start + width, length)
            left_end, right_end = right, min(start + 2 * width, length)
            while left < left_end and right < right_end:
                a, b = order[left], order[right]
                meter.take("sort_compare")
                if (remainders[a] > remainders[b]
                        or (remainders[a] == remainders[b] and a < b)):
                    chosen = a
                    left += 1
                else:
                    chosen = b
                    right += 1
                meter.take("sort_assign")
                merged.append(chosen)
            while left < left_end:
                meter.take("sort_assign")
                merged.append(order[left])
                left += 1
            while right < right_end:
                meter.take("sort_assign")
                merged.append(order[right])
                right += 1
        meter.take("sort_pass")
        order, width = merged, 2 * width
    height = (length - 1).bit_length()
    local = meter.active["counts"]
    if (len(order) != length or len(set(order)) != length
            or local["sort_assign"] != length * height
            or local["sort_compare"] > length * height - length + 1):
        raise BridgeError("MERGE_INVARIANT")
    return tuple(order)


def quantize_row(words, meter, index):
    meter.begin(index)
    meter.check("row_first")
    if type(words) is not tuple or not 2 <= len(words) <= 256:
        raise BridgeError("ROW_AXIS")
    length = len(words)
    meter.active["axis_length"] = length
    integers, total, counts, remainders = [], 0, [], []
    for position, word in enumerate(words):
        if position % 16 == 0:
            meter.check("decode_block")
        integer = _decode(word, meter)
        integers.append(integer)
        total = meter.bound(total + integer)
        meter.active["source_common_units_sum"] = total
    meter.take("source_fraction")
    exact_sum = Fraction(total, 1 << 1074)
    meter.active["exact_source_sum"] = (str(exact_sum.numerator), str(exact_sum.denominator))
    if total <= 0:
        raise BridgeError("ZERO_SOURCE_MASS")
    for position, integer in enumerate(integers):
        if position % 16 == 0:
            meter.check("gate_division_block")
        meter.take("gate")
        if meter.bound(INPUT_GATE_DENOMINATOR * integer) < total:
            raise BridgeError("NORMALIZED_INPUT_FLOOR")
        meter.active["gates_passed"] += 1
        numerator = meter.bound(DENOMINATOR * integer)
        meter.take("division")
        count, remainder = divmod(numerator, total)
        counts.append(count)
        remainders.append(remainder)
        meter.active["counts_partial"] = counts
        meter.active["divisions_completed"] += 1
    remaining = DENOMINATOR - sum(counts)
    if not 0 <= remaining < length or min(counts) < MINIMUM_COUNT:
        raise BridgeError("ROUNDING_PRECONDITION")
    order = _order(tuple(remainders), meter)
    for position in order[:remaining]:
        meter.take("increment")
        counts[position] += 1
    if (sum(counts) != DENOMINATOR or min(counts) < MINIMUM_COUNT
            or max(counts) > DENOMINATOR or any(c.bit_length() > 25 for c in counts)):
        raise BridgeError("OUTPUT_INVARIANT")
    probabilities = []
    for count in counts:
        meter.take("output_fraction")
        probabilities.append(Fraction(count, DENOMINATOR))
    meter.active["arithmetic_complete"] = True
    meter.check("row_final")
    meter.active["final_checkpoint_passed"] = True
    result = QuantizedRow(words, exact_sum, total, tuple(counts), tuple(probabilities),
        remaining, tuple(meter.active["counts"].items()))
    meter.rows_completed += 1
    meter.destination["completed_rows"].append(result.record())
    meter.sync()
    return result
