"""Exact Fraction arithmetic and a zero-birth, exogenous-history sensitivity reference."""
from fractions import Fraction
from wire import Q, BIRTH, ADVANCE, READ, words, signed


def nearest_even(value):
    lower = value.numerator // value.denominator
    residual = value - lower
    if residual > Fraction(1, 2) or (residual == Fraction(1, 2) and lower % 2):
        return lower + 1
    return lower


def one_step(raw_state, operation, b, g):
    """Arithmetic-only for a structurally valid state; no zero-birth claim."""
    state = words(raw_state)
    v = state[5]
    traces = [signed(state[13 + 8 * j]) for j in range(8)]
    if operation == BIRTH:
        after = [0] + traces[:7]
    elif operation == ADVANCE:
        after = [nearest_even(Fraction(3 * e, 4) + (b if j == 0 else 0))
                 if j < v else 0 for j, e in enumerate(traces)]
    else:
        after = traces
    credits = [nearest_even(Fraction(e * g, Q)) for e in traces] if operation == READ else [0] * 8
    return tuple(after), tuple(credits)


class ContinuousHistory:
    """Only attach to a chain whose actual first input is the declared genesis."""
    def __init__(self):
        self.eligibility = {}
        self.current = 0
        self.ticks = 0

    def advance(self, operation, b, g):
        if operation == BIRTH:
            self.current += 1
            self.eligibility[self.current] = Fraction(0)
        elif operation == ADVANCE:
            for version, value in self.eligibility.items():
                injection = Fraction(b, Q) if version == self.current else Fraction(0)
                self.eligibility[version] = Fraction(3, 4) * value + injection
            self.ticks += 1
        return {
            version: Fraction(g, Q) * value if operation == READ else Fraction(0)
            for version, value in self.eligibility.items()
        }

    def compare(self, raw_state, credits, operation, exact_credit):
        state = words(raw_state)
        if state[5] != self.current or state[3] != self.ticks:
            raise ValueError("reference and actual version/tick differ")
        errors = []
        for j in range(self.current):
            version = self.current - j
            e = Fraction(signed(state[13 + 8 * j]), Q)
            error = abs(e - self.eligibility[version])
            if error > Fraction(2, Q):
                raise ValueError("zero-birth trace bound failed")
            if operation == READ and abs(Fraction(credits[j], Q) - exact_credit[version]) > Fraction(5, 2 * Q):
                raise ValueError("zero-birth credit bound failed")
            errors.append(error)
        return max(errors, default=Fraction(0))
