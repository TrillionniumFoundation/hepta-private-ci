"""Bounded Python-integer model of the reviewed downward dyadic kernel.

Research source only, not native/u256 execution. Gaussian gates are external.
Every nonzero value is in (0,1]; invalid ranges or budgets explicitly refuse.
"""
from dataclasses import dataclass


class WordRefusal(ValueError):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail
        super().__init__(code + ":" + detail)


def _integer(value, name, lo, hi):
    if type(value) is not int or not lo <= value <= hi:
        raise WordRefusal("word_input", name)
    return value


@dataclass(frozen=True)
class Word:
    mantissa: int
    exponent: int


@dataclass(frozen=True)
class WordProfile:
    mantissa_bits: int
    exponent_bits: int
    gate_bits: int
    readout_bits: int
    groups: int
    sum_bits: int
    posterior_bits: int
    largest_factor_coordinates: int
    temporary_bits: int

    def __post_init__(self):
        p = _integer(self.mantissa_bits, "mantissa_bits", 2, 256)
        eb = _integer(self.exponent_bits, "exponent_bits", 2, 32)
        pg = _integer(self.gate_bits, "gate_bits", 0, 256)
        pb = _integer(self.readout_bits, "readout_bits", 2, 128)
        g = _integer(self.groups, "groups", 1, 16)
        ps = _integer(self.sum_bits, "sum_bits", 1, 256)
        pc = _integer(self.posterior_bits, "posterior_bits", 0, 256)
        dg = _integer(self.largest_factor_coordinates, "factor_coordinates", 2, 1024)
        width = _integer(self.temporary_bits, "temporary_bits", 1, 8192)
        required = max(pg + 1, pb + 1, g + 1, pg + pb + 1, 2 * p + 1,
                       ps + (dg - 1).bit_length() + 1, pc + ps + 1)
        if required > width:
            raise WordRefusal("word_admission", "post-gate temporary width")
        ke = 2 * pg + g * pb + 2 * g + 4
        if 2 * (ke + p) + 2 > (1 << (eb - 1)) - 1:
            raise WordRefusal("exponent_admission", "temporary signed exponent range")

    @property
    def exponent_minimum(self):
        return -(2 * self.gate_bits + self.groups * self.readout_bits
                 + 2 * self.groups + 4) - self.mantissa_bits

    @property
    def exponent_maximum(self):
        return 1 - self.mantissa_bits


class WordBudget:
    """Charged categories are not CPU-instruction or successful-API counts."""
    def __init__(self, profile, work_limit):
        if type(profile) is not WordProfile:
            raise WordRefusal("word_input", "WordProfile required")
        self.profile = profile
        self.limit = _integer(work_limit, "work_limit", 1, 20_000_000)
        self.attempted = self.charged = self.refused = 0
        self.categories = {}
        self.peak_integer_bits = self.peak_bound_bits = 0
        self.exponent_low = self.exponent_high = None

    def charge(self, category, units=1):
        _integer(units, "charge_units", 1, 1_000_000)
        self.attempted += units
        if self.charged + units > self.limit:
            self.refused += 1
            raise WordRefusal("word_budget_exhausted", category)
        self.charged += units
        self.categories[category] = self.categories.get(category, 0) + units

    def checked_integer(self, value, name):
        self.charge("integer_validation")
        if type(value) is not int or value < 0:
            raise WordRefusal("word_input", name)
        self.peak_integer_bits = max(self.peak_integer_bits, value.bit_length())
        if value.bit_length() > self.profile.temporary_bits:
            raise WordRefusal("word_overflow", name)
        return value

    def product(self, a, b):
        self.checked_integer(a, "multiply.left")
        self.checked_integer(b, "multiply.right")
        self.charge("integer_multiply")
        self.peak_bound_bits = max(self.peak_bound_bits, a.bit_length() + b.bit_length())
        if a.bit_length() + b.bit_length() > self.profile.temporary_bits:
            raise WordRefusal("word_overflow", "pre-multiplication bound")
        return a * b

    def add(self, a, b):
        self.checked_integer(a, "add.left")
        self.checked_integer(b, "add.right")
        self.charge("integer_add")
        self.peak_bound_bits = max(self.peak_bound_bits, max(a.bit_length(), b.bit_length()) + 1)
        if max(a.bit_length(), b.bit_length()) + 1 > self.profile.temporary_bits:
            raise WordRefusal("word_overflow", "pre-addition bound")
        return a + b

    def left_shift(self, a, shift):
        self.checked_integer(a, "shift.value")
        _integer(shift, "left_shift", 0, self.profile.temporary_bits)
        self.charge("integer_left_shift")
        self.peak_bound_bits = max(self.peak_bound_bits, a.bit_length() + shift)
        if a.bit_length() + shift > self.profile.temporary_bits:
            raise WordRefusal("word_overflow", "pre-shift bound")
        return a << shift

    def exponent(self, value, normalized=False):
        self.charge("exponent_validation")
        bound = (1 << (self.profile.exponent_bits - 1)) - 1
        _integer(value, "exponent", -bound - 1, bound)
        self.exponent_low = value if self.exponent_low is None else min(value, self.exponent_low)
        self.exponent_high = value if self.exponent_high is None else max(value, self.exponent_high)
        if normalized and not self.profile.exponent_minimum <= value <= self.profile.exponent_maximum:
            raise WordRefusal("exponent_range", "normalized value outside proved range")
        return value

    def record(self):
        return {
            "schema": "hepta.heat-word-budget.v1",
            "charged_units": self.charged, "attempted_units": self.attempted,
            "refused_charge_requests": self.refused, "limit": self.limit,
            "categories": dict(sorted(self.categories.items())),
            "largest_checked_integer_bits": self.peak_integer_bits,
            "largest_preoperation_bound_bits": self.peak_bound_bits,
            "observed_exponent_min": self.exponent_low,
            "observed_exponent_max": self.exponent_high,
            "primitive_instruction_count": False, "native_execution": False,
        }


def validate_word(value, budget):
    budget.charge("word_validation")
    if type(value) is not Word:
        raise WordRefusal("word_input", "Word required")
    m = budget.checked_integer(value.mantissa, "mantissa")
    if m == 0:
        if type(value.exponent) is not int or value.exponent != 0:
            raise WordRefusal("noncanonical_zero", "zero exponent must be zero")
        return value
    if m.bit_length() != budget.profile.mantissa_bits:
        raise WordRefusal("mantissa_range", "nonzero mantissa must have p bits")
    budget.exponent(value.exponent, normalized=True)
    if (value.exponent == budget.profile.exponent_maximum and
            m != 1 << (budget.profile.mantissa_bits - 1)):
        raise WordRefusal("word_unit_domain", "value exceeds one")
    return value


def normalize(integer, exponent, budget):
    """Fp(integer * 2**exponent), without materializing a power denominator."""
    budget.charge("word_normalize")
    a = budget.checked_integer(integer, "normalization.integer")
    budget.exponent(exponent)
    if a == 0:
        return Word(0, 0)
    top = a.bit_length() + exponent
    if top > 1 or (top == 1 and a & (a - 1)):
        raise WordRefusal("word_unit_domain", "exact input exceeds one")
    shift = a.bit_length() - budget.profile.mantissa_bits
    if shift > 0:
        budget.charge("integer_right_shift")
        m = a >> shift
    elif shift < 0:
        m = budget.left_shift(a, -shift)
    else:
        m = a
    e = budget.exponent(exponent + shift, normalized=True)
    return validate_word(Word(m, e), budget)


def multiply(left, right, budget):
    budget.charge("word_multiply")
    validate_word(left, budget)
    validate_word(right, budget)
    if left.mantissa == 0 or right.mantissa == 0:
        budget.charge("exact_zero_product")
        return Word(0, 0)
    exponent = budget.exponent(left.exponent + right.exponent)
    integer = budget.product(left.mantissa, right.mantissa)
    return normalize(integer, exponent, budget)


def add(left, right, budget):
    budget.charge("word_add")
    validate_word(left, budget)
    validate_word(right, budget)
    if left.mantissa == 0:
        budget.charge("exact_zero_add")
        return right
    if right.mantissa == 0:
        budget.charge("exact_zero_add")
        return left
    if left.exponent < right.exponent:
        left, right = right, left
    gap = budget.exponent(left.exponent - right.exponent)
    if gap >= budget.profile.mantissa_bits:
        if left.exponent == budget.profile.exponent_maximum:
            raise WordRefusal("word_unit_domain", "one plus a positive value")
        budget.charge("distant_add_discard")
        return left
    integer = budget.add(budget.left_shift(left.mantissa, gap), right.mantissa)
    return normalize(integer, right.exponent, budget)


def scaled_integer(value, maximum_exponent, budget):
    """floor(2**ps * value / 2**(maximum_exponent+p)), bounded shifts."""
    budget.charge("common_scale")
    validate_word(value, budget)
    budget.exponent(maximum_exponent, normalized=True)
    if value.mantissa == 0:
        return 0
    if value.exponent > maximum_exponent:
        raise WordRefusal("scale_order", "maximum exponent is too small")
    shift = budget.profile.sum_bits - budget.profile.mantissa_bits - (
        maximum_exponent - value.exponent)
    budget.exponent(shift)
    if shift >= 0:
        out = budget.left_shift(value.mantissa, shift)
    elif -shift >= value.mantissa.bit_length():
        budget.charge("distant_scale_zero")
        out = 0
    else:
        budget.charge("integer_right_shift")
        out = value.mantissa >> (-shift)
    if out >= 1 << budget.profile.sum_bits:
        raise WordRefusal("scale_range", "scaled coordinate must be below Qs")
    return out


def _rank_remainders(remainders, budget):
    """Stable merge sort with charged comparisons and writes; index breaks ties."""
    order = list(range(len(remainders)))
    span = 1
    while span < len(order):
        merged = []
        for start in range(0, len(order), 2 * span):
            middle, end = min(start + span, len(order)), min(start + 2 * span, len(order))
            left, right = start, middle
            while left < middle and right < end:
                budget.charge("remainder_compare")
                a, b = order[left], order[right]
                choose_left = (remainders[a] > remainders[b] or
                               (remainders[a] == remainders[b] and a < b))
                chosen = a if choose_left else b
                left += choose_left
                right += not choose_left
                budget.charge("sort_write")
                merged.append(chosen)
            for index in range(left, middle):
                budget.charge("sort_write")
                merged.append(order[index])
            for index in range(right, end):
                budget.charge("sort_write")
                merged.append(order[index])
        order = merged
        span *= 2
    return order


def quantize_weights(weights, budget):
    """Exact largest remainder h/H -> Qc with actual integer-operation charges."""
    budget.charge("posterior_quantize")
    if type(weights) is not tuple or not 2 <= len(weights) <= budget.profile.largest_factor_coordinates:
        raise WordRefusal("weight_shape", "invalid complete factor posterior")
    maximum = (1 << budget.profile.sum_bits) - 1
    total = 0
    for value in weights:
        budget.checked_integer(value, "scaled_weight")
        if value > maximum:
            raise WordRefusal("scale_range", "weight exceeds common scale")
        total = budget.add(total, value)
    if total == 0:
        raise WordRefusal("zero_scaled_mass", "H must be strictly positive")
    grid = 1 << budget.profile.posterior_bits
    floors, remainders, floor_total = [], [], 0
    for value in weights:
        scaled = budget.product(grid, value)
        budget.charge("integer_divmod")
        quotient, remainder = divmod(scaled, total)
        floors.append(quotient)
        remainders.append(remainder)
        floor_total = budget.add(floor_total, quotient)
    budget.charge("integer_subtract")
    missing = grid - floor_total
    if not 0 <= missing < len(weights):
        raise WordRefusal("remainder_invariant", "invalid remainder-unit count")
    if missing:
        order = _rank_remainders(remainders, budget)
        for index in order[:missing]:
            floors[index] = budget.add(floors[index], 1)
    check = 0
    for value in floors:
        check = budget.add(check, value)
    if check != grid:
        raise WordRefusal("posterior_mass", "saved posterior does not sum to Qc")
    return tuple(floors)


def quantize_words(values, budget):
    budget.charge("word_posterior_normalize")
    if type(values) is not tuple or not 2 <= len(values) <= budget.profile.largest_factor_coordinates:
        raise WordRefusal("weight_shape", "invalid word posterior shape")
    nonzero = []
    for value in values:
        validate_word(value, budget)
        if value.mantissa:
            nonzero.append(value.exponent)
    if not nonzero:
        raise WordRefusal("zero_posterior_mass", "all posterior weights are zero")
    maximum = max(nonzero)
    return quantize_weights(tuple(scaled_integer(x, maximum, budget) for x in values), budget)


def to_record(value):
    if (type(value) is Word and type(value.mantissa) is int and value.mantissa >= 0
            and type(value.exponent) is int and (value.mantissa != 0 or value.exponent == 0)):
        return {"mantissa": str(value.mantissa), "exponent": value.exponent}
    raise WordRefusal("word_record", "Word required")
