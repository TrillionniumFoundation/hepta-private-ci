"""Independent raw polynomial-moment reference; never imports centered JVP/VJP."""
from fractions import Fraction as Q


class PolynomialArithmetic:
    def __init__(self, cap=100000, bit_cap=4096, degree_cap=16):
        self.cap, self.bit_cap, self.degree_cap = cap, bit_cap, degree_cap
        self.attempted = self.completed = 0
        self.last = None

    def scalar(self, kind, a, b):
        if type(a) is not Q or type(b) is not Q:
            raise ValueError("exact polynomial coefficients required")
        for value in (a, b):
            if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.bit_cap:
                raise ValueError("reference input bit limit")
        self.attempted += 1
        self.last = {"operation": kind, "a": a, "b": b, "returned": None}
        if self.attempted > self.cap:
            raise ValueError("reference wrapper limit")
        if kind == "+":
            value = a + b
        elif kind == "-":
            value = a - b
        elif kind == "*":
            value = a * b
        elif kind == "/":
            value = a / b
        else:
            raise ValueError("reference operation")
        self.completed += 1
        self.last["returned"] = value
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.bit_cap:
            raise ValueError("reference result bit limit")
        return value

    def add(self, a, b, subtract=False):
        size = max(len(a), len(b))
        if size - 1 > self.degree_cap:
            raise ValueError("polynomial degree limit")
        return tuple(self.scalar("-" if subtract else "+",
                                 a[i] if i < len(a) else Q(0),
                                 b[i] if i < len(b) else Q(0)) for i in range(size))

    def multiply(self, a, b):
        size = len(a) + len(b) - 1
        if size - 1 > self.degree_cap:
            raise ValueError("polynomial degree limit")
        out = [Q(0)] * size
        for i, x in enumerate(a):
            for j, y in enumerate(b):
                out[i+j] = self.scalar("+", out[i+j], self.scalar("*", x, y))
        return tuple(out)

    def total(self, polynomials):
        out = (Q(0),)
        for value in polynomials:
            out = self.add(out, value)
        return out

    def quotient_at_zero(self, numerator, denominator):
        n0, d0 = numerator[0], denominator[0]
        n1 = numerator[1] if len(numerator) > 1 else Q(0)
        d1 = denominator[1] if len(denominator) > 1 else Q(0)
        value = self.scalar("/", n0, d0)
        derivative = self.scalar("/", self.scalar("-", self.scalar("*", n1, d0),
                                                   self.scalar("*", n0, d1)),
                                 self.scalar("*", d0, d0))
        return value, derivative

    def report(self):
        return {"attempted": self.attempted, "completed": self.completed,
                "operation_cap": self.cap, "fraction_bit_cap": self.bit_cap,
                "polynomial_degree_cap": self.degree_cap,
                "count_scope": "reference scalar coefficient wrappers only"}


def raw_polynomial_reference(weights, x, y, arithmetic):
    """Construct exact raw numerator polynomials first; differentiate only ratios."""
    p = arithmetic
    n, d, r = len(weights), len(x[0]), len(y[0])
    if not 2 <= n <= 4 or d not in (1, 2) or r not in (1, 2):
        raise ValueError("fixed reference dimensions")
    W = p.total(weights)
    Sx = [p.total(p.multiply(weights[i], x[i][j]) for i in range(n)) for j in range(d)]
    Sy = [p.total(p.multiply(weights[i], y[i][j]) for i in range(n)) for j in range(r)]
    Sxx = [[p.total(p.multiply(weights[i], p.multiply(x[i][j], x[i][k]))
                    for i in range(n)) for k in range(d)] for j in range(d)]
    Syx = [[p.total(p.multiply(weights[i], p.multiply(y[i][j], x[i][k]))
                    for i in range(n)) for k in range(d)] for j in range(r)]
    NC = [[p.add(p.multiply(W, Sxx[j][k]), p.multiply(Sx[j], Sx[k]), True)
           for k in range(d)] for j in range(d)]
    NB = [[p.add(p.multiply(W, Syx[j][k]), p.multiply(Sy[j], Sx[k]), True)
           for k in range(d)] for j in range(r)]
    W2 = p.multiply(W, W)
    mu = [p.quotient_at_zero(v, W) for v in Sx]
    nu = [p.quotient_at_zero(v, W) for v in Sy]
    C = [[p.quotient_at_zero(v, W2) for v in row] for row in NC]
    B = [[p.quotient_at_zero(v, W2) for v in row] for row in NB]
    if d == 1:
        Z = [[p.quotient_at_zero(row[0], NC[0][0])] for row in NB]
        Z_denominator = NC[0][0]
        Z_numerators = [[row[0]] for row in NB]
    else:
        det = p.add(p.multiply(NC[0][0], NC[1][1]), p.multiply(NC[0][1], NC[1][0]), True)
        Z_numerators = [[p.add(p.multiply(row[0], NC[1][1]), p.multiply(row[1], NC[1][0]), True),
                         p.add(p.multiply(row[1], NC[0][0]), p.multiply(row[0], NC[0][1]), True)]
                        for row in NB]
        Z = [[p.quotient_at_zero(v, det) for v in row] for row in Z_numerators]
        Z_denominator = det
    return {"W": W, "Sx": Sx, "Sy": Sy, "NC": NC, "NB": NB,
            "mu_pairs": mu, "nu_pairs": nu, "C_pairs": C, "B_pairs": B,
            "Z_pairs": Z, "Z_numerators": Z_numerators, "Z_denominator": Z_denominator}
