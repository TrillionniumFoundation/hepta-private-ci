"""Independent degree-five quotient oracle for sealed trainable-critic positives.

This file imports no candidate module. It is not imported by the production
package. A future qualification runner must seal every candidate result before
importing this oracle. No candidate or oracle has been executed in this version.
"""

from fractions import Fraction
from time import monotonic_ns

ZERO = Fraction(0)
MAX_STEPS = 8192
MAX_BITS = 524288


class ReferenceFailure(RuntimeError):
    def __init__(self, code, steps):
        self.code, self.steps = code, steps
        super().__init__(code)


class ReferenceDeadline(TimeoutError):
    def __init__(self, steps):
        self.code, self.steps = "REFERENCE_DEADLINE", steps
        super().__init__(self.code)


class ReferenceArithmetic:
    def __init__(self, deadline_ns):
        if type(deadline_ns) is not int or deadline_ns < 0:
            raise TypeError("reference deadline")
        self.deadline = min(deadline_ns, monotonic_ns() + 5_000_000_000)
        self.steps = 0

    def check(self, value):
        if type(value) is not Fraction:
            raise ReferenceFailure("REFERENCE_FRACTION", self.steps)
        if (value.denominator <= 0
                or value.numerator.bit_length() > MAX_BITS
                or value.denominator.bit_length() > MAX_BITS):
            raise ReferenceFailure("REFERENCE_BITS", self.steps)

    def op(self, kind, a, b):
        self.steps += 1
        if monotonic_ns() >= self.deadline:
            raise ReferenceDeadline(self.steps)
        if self.steps > MAX_STEPS:
            raise ReferenceFailure("REFERENCE_WORK_LIMIT", self.steps)
        self.check(a)
        self.check(b)
        if kind == "+":
            value = a + b
        elif kind == "-":
            value = a - b
        elif kind == "*":
            value = a * b
        elif kind == "/":
            if b.numerator == 0:
                raise ReferenceFailure("REFERENCE_ZERO_DIVISOR", self.steps)
            value = a / b
        else:
            raise ReferenceFailure("REFERENCE_OPERATION", self.steps)
        self.check(value)
        return value

    def add(self, a, b):
        return self.op("+", a, b)

    def sub(self, a, b):
        return self.op("-", a, b)

    def mul(self, a, b):
        return self.op("*", a, b)

    def div(self, a, b):
        return self.op("/", a, b)

    def total(self, values):
        out = ZERO
        for value in values:
            out = self.add(out, value)
        return out


def _convolution(left, right, arithmetic):
    out = [ZERO] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i + j] = arithmetic.add(
                out[i + j], arithmetic.mul(a, b))
    return tuple(out)


def polynomial_reference(*, belief, kernel, belief_direction,
                         kernel_direction, critics, critic_direction, deadline_ns):
    n, y_count = len(belief), len(critics)
    if not 1 <= n <= 4 or not 1 <= y_count <= 4:
        raise ReferenceFailure("REFERENCE_SHAPE", 0)
    # This oracle's domain is the sealed, predeclared positive fixture table.
    # It does not replace the production input admission or certify new inputs.
    arithmetic = ReferenceArithmetic(deadline_ns)
    rows = []
    for y in range(y_count):
        mass_polynomials = []
        for j in range(n):
            coefficients = [ZERO, ZERO, ZERO]
            for x in range(n):
                term = _convolution(
                    (belief[x], belief_direction[x]),
                    (kernel[x][j][y], kernel_direction[x][j][y]),
                    arithmetic,
                )
                for degree in range(3):
                    coefficients[degree] = arithmetic.add(
                        coefficients[degree], term[degree])
            mass_polynomials.append(tuple(coefficients))
        q = tuple(arithmetic.total(p[degree] for p in mass_polynomials)
                  for degree in range(3))
        a = [ZERO] * 6
        fixed_critic_a = None
        for critic_degree in range(2):
            coefficient = (critics[y] if critic_degree == 0
                           else critic_direction[y])
            for i in range(n):
                for j in range(n):
                    for left_degree in range(3):
                        for right_degree in range(3):
                            term = arithmetic.mul(
                                mass_polynomials[i][left_degree],
                                mass_polynomials[j][right_degree])
                            term = arithmetic.mul(term, coefficient[i][j])
                            degree = left_degree + right_degree + critic_degree
                            a[degree] = arithmetic.add(a[degree], term)
            if critic_degree == 0:
                fixed_critic_a = tuple(a)
        if q[0] > ZERO:
            q2 = arithmetic.mul(q[0], q[0])
            q3 = arithmetic.mul(q2, q[0])
            q4 = arithmetic.mul(q3, q[0])
            a_squared = arithmetic.mul(a[0], a[0])
            first = arithmetic.div(a[0], q[0])
            second = arithmetic.div(a_squared, q3)
            d_first = arithmetic.div(arithmetic.sub(
                arithmetic.mul(a[1], q[0]),
                arithmetic.mul(a[0], q[1])), q2)
            left = arithmetic.mul(Fraction(2), arithmetic.mul(
                arithmetic.mul(a[0], a[1]), q[0]))
            right = arithmetic.mul(Fraction(3),
                                   arithmetic.mul(a_squared, q[1]))
            d_second = arithmetic.div(arithmetic.sub(left, right), q4)
            kind = "POSITIVE_MASS"
        elif q[0] == ZERO and q[1] > ZERO:
            if a[0] != ZERO or a[1] != ZERO:
                raise ReferenceFailure("POLYNOMIAL_SUPPORT_ORDER", arithmetic.steps)
            first = second = ZERO
            q3 = arithmetic.mul(arithmetic.mul(q[1], q[1]), q[1])
            d_first = arithmetic.div(a[2], q[1])
            d_second = arithmetic.div(arithmetic.mul(a[2], a[2]), q3)
            kind = "FIRST_ORDER_SUPPORT_BIRTH"
        elif q[0] == ZERO and q[1] == ZERO:
            if any(value != ZERO for value in a[:4]):
                raise ReferenceFailure("POLYNOMIAL_SECOND_ORDER", arithmetic.steps)
            first = second = d_first = d_second = ZERO
            kind = "ZERO_FIRST_ORDER_MASS"
        else:
            raise ReferenceFailure("REFERENCE_LOCAL_DOMAIN", arithmetic.steps)
        rows.append({
            "kind": kind,
            "mass_polynomials": tuple(mass_polynomials),
            "probability_polynomial": q,
            "critic_mass_polynomial": tuple(a),
            "fixed_critic_mass_polynomial": fixed_critic_a,
            "first": first,
            "second": second,
            "first_direction": d_first,
            "second_direction": d_second,
        })
    mean = arithmetic.total(row["first"] for row in rows)
    second = arithmetic.total(row["second"] for row in rows)
    d_mean = arithmetic.total(row["first_direction"] for row in rows)
    d_second = arithmetic.total(row["second_direction"] for row in rows)
    variance = arithmetic.sub(second, arithmetic.mul(mean, mean))
    d_variance = arithmetic.sub(
        d_second, arithmetic.mul(Fraction(2), arithmetic.mul(mean, d_mean)))
    if monotonic_ns() >= arithmetic.deadline:
        raise ReferenceDeadline(arithmetic.steps)
    return {
        "branches": tuple(rows), "mean": mean, "second_moment": second,
        "variance": variance, "mean_direction": d_mean,
        "second_moment_direction": d_second,
        "variance_direction": d_variance,
        "arithmetic_steps": arithmetic.steps, "execution_authority": "DENY_ALL",
    }
