"""Exact parameters and counted Decimal primitives; no qualification at import."""
from decimal import Decimal
from fractions import Fraction
import time

D = Fraction(1, 32)
L = Fraction(2)
RESET = Fraction(1, 5)
TAU = Fraction(1, 10)
R_LEVELS = (1, 2, 4, 8)
B_VALUES = tuple(map(Fraction, ("-9/20", "-1/4", "-19/80", "-17/80", "-1/20")))
NU_VALUES = tuple(map(Fraction, ("-11/10", "-1/2", "0", "1/10")))
S_VALUES = tuple(map(Fraction, ("1/10", "1/2", "2")))
B_INTERIOR = tuple(map(Fraction, ("-1/4", "-19/80", "-17/80")))
PHASES = tuple(map(Fraction, ("0", "1/8", "1/4", "1/2", "3/4", "7/8")))

def dec(value):
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("binary float and bool are not admitted")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, Fraction):
        return Decimal(value.numerator) / Decimal(value.denominator)
    if isinstance(value, (int, str)):
        return Decimal(value)
    raise ValueError("unsupported numeric input")

def exact(value):
    if not isinstance(value, Fraction):
        raise ValueError("Fraction parameter required")
    return value

def scaled(actual, expected):
    actual, expected = dec(actual), dec(expected)
    if not actual.is_finite() or not expected.is_finite():
        raise ValueError("nonfinite comparison")
    return abs(actual - expected) / (1 + abs(expected))

class Work:
    """Counts named calls, not a claim to count every arithmetic instruction."""
    def __init__(self, deadline_ns):
        self.deadline_ns = deadline_ns
        self.counts = {}
        self.current = {"stage":"not_started"}
    def check(self):
        if time.monotonic_ns() >= self.deadline_ns:
            raise TimeoutError("predeclared child soft deadline")
    def hit(self, name, amount=1):
        self.check()
        self.counts[name] = self.counts.get(name, 0) + amount
    def snapshot(self, stage, values):
        self.current = {"stage":stage,"values":values}
    def exp(self, x):
        self.hit("decimal_exp_calls")
        self.current["primitive"] = {"name":"exp","input":x}
        out = dec(x).exp()
        self.current["primitive"]["output"] = out
        return out
    def log(self, x):
        self.hit("decimal_ln_calls")
        self.current["primitive"] = {"name":"ln","input":x}
        out = dec(x).ln()
        self.current["primitive"]["output"] = out
        return out
    def sqrt(self, x):
        self.hit("decimal_sqrt_calls")
        self.current["primitive"] = {"name":"sqrt","input":x}
        out = dec(x).sqrt()
        self.current["primitive"]["output"] = out
        return out
    def sinh(self, x):
        return (self.exp(x) - self.exp(-x)) / 2
    def cosh(self, x):
        return (self.exp(x) + self.exp(-x)) / 2
