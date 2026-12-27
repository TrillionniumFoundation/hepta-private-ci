"""Bounded exact arithmetic for one fixed FIT240 surrogate update."""
import math
import time

Q = 1 << 24
BITS = 2048
INTERMEDIATE_BITS = 4097
CAPS = {"integer_operations": 32000000, "rational_constructions": 300000,
        "gcd_steps": 1000000, "isqrt_calls": 128, "guards": 32000000}
ZERO = (0, 1)
ONE = (1, 1)


class Stopped(RuntimeError):
    pass


class Exact:
    def __init__(self, deadline, profile=False):
        self.deadline = deadline
        self._limits = dict(CAPS)
        if profile:
            self._limits["integer_operations"] = 600000
            self._limits["guards"] = 2000000
        self._work = {key: 0 for key in CAPS}
        self._work.update(max_intermediate_bits=1, max_reduced_bits=1)

    @property
    def work(self):
        return dict(self._work)

    @property
    def limits(self):
        return dict(self._limits)

    def tick(self):
        if time.monotonic() >= self.deadline:
            raise Stopped("work_deadline")

    def charge(self, key, amount=1):
        self.tick()
        if type(amount) is not int or amount < 0 or key not in CAPS:
            raise ValueError("meter_increment")
        if self._work[key] + amount > self._limits[key]:
            raise Stopped("budget_exhausted:" + key)
        self._work[key] += amount

    def need(self, test, rule):
        self.charge("guards")
        if not test:
            raise ValueError(rule)

    def integer(self, value):
        self.need(type(value) is int, "integer_operand")
        bits = max(1, abs(value).bit_length())
        self._work["max_intermediate_bits"] = max(
            self._work["max_intermediate_bits"], bits)
        if bits > INTERMEDIATE_BITS:
            raise Stopped("intermediate_bits")
        return value

    def add(self, a, b):
        self.charge("integer_operations")
        return self.integer(a + b)

    def sub(self, a, b):
        self.charge("integer_operations")
        return self.integer(a - b)

    def mul(self, a, b):
        self.charge("integer_operations")
        return self.integer(a * b)

    def divmod(self, a, b):
        self.charge("integer_operations")
        self.need(type(b) is int and b > 0, "positive_integer_divisor")
        q, r = divmod(a, b)
        return self.integer(q), self.integer(r)

    def compare(self, a, b):
        self.charge("integer_operations")
        return (a > b) - (a < b)

    def gcd(self, a, b):
        a, b = abs(a), abs(b)
        while b:
            self.charge("gcd_steps")
            _, r = self.divmod(a, b)
            a, b = b, r
        return a

    def rational(self, n, d=1):
        self.charge("rational_constructions")
        n, d = self.integer(n), self.integer(d)
        self.need(d != 0, "nonzero_rational_denominator")
        if d < 0:
            n, d = -n, -d
        g = self.gcd(n, d)
        n, rem_n = self.divmod(n, g)
        d, rem_d = self.divmod(d, g)
        self.need(rem_n == rem_d == 0, "gcd_division")
        bits = max(abs(n).bit_length(), d.bit_length(), 1)
        self._work["max_reduced_bits"] = max(self._work["max_reduced_bits"], bits)
        if bits > BITS:
            raise Stopped("reduced_bits")
        return n, d

    def read(self, value):
        self.need(type(value) is list and len(value) == 2, "rational_pair")
        n, d = value
        self.need(type(n) is type(d) is str and 1 <= len(n) <= 618
                  and 1 <= len(d) <= 617, "bounded_decimal_pair")
        self.need(n.isascii() and d.isascii() and (n == "0" or (n[0] != "-" and n.isdigit() and n[0] != "0")
                   or (n[0] == "-" and n[1:].isdigit() and n[1] != "0"))
                  and d.isdigit() and d[0] != "0", "canonical_decimal_pair")
        a, b = int(n), int(d)
        result = self.rational(a, b)
        self.need(result == (a, b), "canonical_reduced_pair")
        return result

    def plus(self, a, b):
        return self.rational(self.add(self.mul(a[0], b[1]),
                                      self.mul(b[0], a[1])),
                             self.mul(a[1], b[1]))

    def minus(self, a, b):
        return self.plus(a, (-b[0], b[1]))

    def times(self, a, b):
        return self.rational(self.mul(a[0], b[0]), self.mul(a[1], b[1]))

    def over(self, a, b):
        self.need(b[0] != 0, "nonzero_rational_divisor")
        return self.rational(self.mul(a[0], b[1]), self.mul(a[1], b[0]))

    def cmp(self, a, b):
        return self.compare(self.mul(a[0], b[1]), self.mul(b[0], a[1]))

    def absolute(self, a):
        return abs(a[0]), a[1]

    def minimum(self, values):
        self.need(bool(values), "nonempty_minimum")
        out = values[0]
        for value in values[1:]:
            if self.cmp(value, out) < 0:
                out = value
        return out

    def maximum(self, values):
        self.need(bool(values), "nonempty_maximum")
        out = values[0]
        for value in values[1:]:
            if self.cmp(value, out) > 0:
                out = value
        return out

    def sqrt_bounds(self, a):
        self.need(a[0] >= 0, "nonnegative_sqrt")
        self.charge("isqrt_calls")
        numerator = self.mul(a[0], 1 << 80)
        scaled, _ = self.divmod(numerator, a[1])
        root = math.isqrt(scaled)
        self.integer(root)
        square = self.mul(root, root)
        exact = self.compare(self.mul(square, a[1]), numerator) == 0
        lo = self.rational(root, 1 << 40)
        hi = lo if exact else self.rational(self.add(root, 1), 1 << 40)
        self.need(self.cmp(self.times(lo, lo), a) <= 0
                  and self.cmp(a, self.times(hi, hi)) <= 0,
                  "exact_sqrt_enclosure")
        return lo, hi

    def directed32(self, a, upward):
        """A bounded directed representation, not candidate or target search."""
        self.need(a[0] >= 0 and type(upward) is bool, "nonnegative_directed32")
        for shift in range(31, -1, -1):
            scaled = self.mul(a[0], 1 << shift)
            value, rem = self.divmod(scaled, a[1])
            if upward and rem:
                value = self.add(value, 1)
            if value <= (1 << 32) - 1:
                out = self.rational(value, 1 << shift)
                self.need(max(abs(out[0]).bit_length(),
                              out[1].bit_length()) <= 32, "external_32bit")
                relation = self.cmp(out, a)
                self.need(relation >= 0 if upward else relation <= 0,
                          "directed32_direction")
                return out
        raise Stopped("coefficient_domain_unresolved")

    def rne(self, a):
        self.need(a[1] > 0, "rne_denominator")
        q, rem = self.divmod(abs(a[0]), a[1])
        twice = self.mul(2, rem)
        if twice > a[1] or (twice == a[1] and q & 1):
            q = self.add(q, 1)
        return -q if a[0] < 0 else q


def wire(a):
    return [str(a[0]), str(a[1])]


def wire_columns(columns):
    return [[wire(value) for value in column] for column in columns]
