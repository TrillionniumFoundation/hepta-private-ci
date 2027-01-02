"""Bounded Python integer/rational operations; no native-word execution claim."""
from fractions import Fraction


class ArithmeticRefusal(ValueError):
    def __init__(self, code, detail):
        self.code, self.detail = code, detail
        super().__init__(code + ":" + detail)


class IntegerBudget:
    """A deterministic work cap. Categories are neither CPU units nor API counts."""
    def __init__(self, bits, work_limit):
        if type(bits) is not int or not 1 <= bits <= 8192:
            raise ArithmeticRefusal("integer_profile", "bits must be 1..8192")
        if type(work_limit) is not int or not 1 <= work_limit <= 20_000_000:
            raise ArithmeticRefusal("integer_profile", "work must be 1..20000000")
        self.bits, self.limit = bits, work_limit
        self.attempted = self.charged = self.refused = 0
        self.peak_checked_bits = self.peak_bound_bits = 0
        self.categories = {}

    def charge(self, category, units=1):
        if type(units) is not int or not 1 <= units <= 1_000_000:
            raise ArithmeticRefusal("integer_input", "invalid charge")
        self.attempted += units
        if self.charged + units > self.limit:
            self.refused += 1
            raise ArithmeticRefusal("integer_budget_exhausted", category)
        self.charged += units
        self.categories[category] = self.categories.get(category, 0) + units

    def bound(self, bits, name):
        self.peak_bound_bits = max(self.peak_bound_bits, bits)
        if bits > self.bits:
            raise ArithmeticRefusal("integer_overflow", name)

    def integer(self, value, name, nonnegative=False):
        self.charge("integer_validation")
        if type(value) is not int or (nonnegative and value < 0):
            raise ArithmeticRefusal("integer_input", name)
        size = value.bit_length()
        self.peak_checked_bits = max(self.peak_checked_bits, size)
        self.bound(size, name)
        return value

    def add(self, left, right):
        self.integer(left, "add.left")
        self.integer(right, "add.right")
        self.charge("integer_add")
        self.bound(max(left.bit_length(), right.bit_length()) + 1, "pre-addition")
        return left + right

    def sub(self, left, right):
        self.integer(left, "sub.left")
        self.integer(right, "sub.right")
        self.charge("integer_subtract")
        self.bound(max(left.bit_length(), right.bit_length()) + 1, "pre-subtraction")
        return left - right

    def mul(self, left, right):
        self.integer(left, "multiply.left")
        self.integer(right, "multiply.right")
        self.charge("integer_multiply")
        self.bound(left.bit_length() + right.bit_length(), "pre-multiplication")
        return left * right

    def shift(self, value, shift):
        self.integer(value, "shift.value")
        if type(shift) is not int or not 0 <= shift <= self.bits:
            raise ArithmeticRefusal("integer_input", "left shift")
        self.charge("integer_left_shift")
        self.bound(value.bit_length() + shift, "pre-shift")
        return value << shift

    def divmod(self, numerator, denominator):
        self.integer(numerator, "divide.numerator")
        self.integer(denominator, "divide.denominator", True)
        if denominator == 0:
            raise ArithmeticRefusal("integer_input", "division by zero")
        self.charge("integer_divmod")
        return divmod(numerator, denominator)

    def compare(self, left, right):
        self.integer(left, "compare.left")
        self.integer(right, "compare.right")
        self.charge("integer_compare")
        return (left > right) - (left < right)

    def total(self, values):
        answer = 0
        for value in values:
            answer = self.add(answer, value)
        return answer

    def rational(self, numerator, denominator=1):
        self.integer(numerator, "rational.numerator")
        self.integer(denominator, "rational.denominator", True)
        if denominator == 0:
            raise ArithmeticRefusal("integer_input", "zero rational denominator")
        self.charge("fraction_reduce")
        result = Fraction(numerator, denominator)
        self.integer(result.numerator, "reduced.numerator")
        self.integer(result.denominator, "reduced.denominator", True)
        return result

    def checked_fraction(self, value):
        if type(value) is not Fraction:
            raise ArithmeticRefusal("integer_input", "Fraction required")
        self.integer(value.numerator, "fraction.numerator")
        self.integer(value.denominator, "fraction.denominator", True)
        return value

    def radd(self, left, right):
        self.checked_fraction(left)
        self.checked_fraction(right)
        numerator = self.add(self.mul(left.numerator, right.denominator),
                             self.mul(right.numerator, left.denominator))
        return self.rational(numerator, self.mul(left.denominator, right.denominator))

    def rsub(self, left, right):
        self.checked_fraction(right)
        return self.radd(left, Fraction(-right.numerator, right.denominator))

    def rmul(self, left, right):
        self.checked_fraction(left)
        self.checked_fraction(right)
        return self.rational(self.mul(left.numerator, right.numerator),
                             self.mul(left.denominator, right.denominator))

    def rdiv(self, left, right):
        self.checked_fraction(left)
        self.checked_fraction(right)
        if right.numerator == 0:
            raise ArithmeticRefusal("integer_input", "zero rational divisor")
        sign = 1 if right.numerator > 0 else -1
        return self.rational(self.mul(sign * left.numerator, right.denominator),
                             self.mul(left.denominator, abs(right.numerator)))

    def rcompare(self, left, right):
        self.checked_fraction(left)
        self.checked_fraction(right)
        return self.compare(self.mul(left.numerator, right.denominator),
                            self.mul(right.numerator, left.denominator))

    def record(self):
        return {
            "schema": "hepta.heat-bounded-python-integer-budget.v1",
            "temporary_bits": self.bits, "limit": self.limit,
            "attempted_units": self.attempted, "charged_units": self.charged,
            "refused_charge_requests": self.refused,
            "categories": dict(sorted(self.categories.items())),
            "largest_checked_integer_bits": self.peak_checked_bits,
            "largest_preoperation_bound_bits": self.peak_bound_bits,
            "primitive_instruction_count": False, "native_execution": False,
        }


def rank_remainders(values, budget):
    """Descending remainder, ascending coordinate tie; charged mergesort."""
    order = list(range(len(values)))
    for value in values:
        budget.integer(value, "remainder", True)
    width = 1
    while width < len(order):
        next_order = []
        for start in range(0, len(order), 2 * width):
            left = order[start:start + width]
            right = order[start + width:start + 2 * width]
            i = j = 0
            while i < len(left) and j < len(right):
                a, b = left[i], right[j]
                comparison = budget.compare(values[a], values[b])
                if comparison > 0 or (comparison == 0 and a < b):
                    next_order.append(a)
                    i += 1
                else:
                    next_order.append(b)
                    j += 1
                budget.charge("sort_write")
            for value in left[i:] + right[j:]:
                next_order.append(value)
                budget.charge("sort_write")
        order = next_order
        width *= 2
    return order


def largest_remainder(weights, denominator, bits, budget):
    if type(weights) is not tuple or not 2 <= len(weights) <= 1024:
        raise ArithmeticRefusal("integer_input", "posterior vector width")
    if type(bits) is not int or not 0 <= bits <= 256:
        raise ArithmeticRefusal("integer_input", "posterior grid")
    for weight in weights:
        budget.integer(weight, "posterior.weight", True)
    budget.integer(denominator, "posterior.denominator", True)
    if denominator == 0 or budget.total(weights) != denominator:
        raise ArithmeticRefusal("posterior_mass", "weights must sum to positive denominator")
    grid = budget.shift(1, bits)
    values, remainders = [], []
    for weight in weights:
        value, remainder = budget.divmod(budget.mul(grid, weight), denominator)
        values.append(value)
        remainders.append(remainder)
    remaining = budget.sub(grid, budget.total(values))
    if not 0 <= remaining < len(values):
        raise ArithmeticRefusal("posterior_mass", "largest-remainder residual")
    for index in rank_remainders(remainders, budget)[:remaining]:
        values[index] = budget.add(values[index], 1)
    if budget.total(values) != grid:
        raise ArithmeticRefusal("posterior_mass", "saved posterior simplex")
    return tuple(values)

