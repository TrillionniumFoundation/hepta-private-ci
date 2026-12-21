"""Explicit rational forward derivatives; no adjoints, sampling, data, or model calls."""
from fractions import Fraction as F

INTERNAL = ((), (1,), (1, 1))
LEAVES = ((0,), (1, 0), (1, 1, 0), (1, 1, 1))
COST = {((), 0): 1, ((), 1): 2, ((1,), 0): 1, ((1,), 1): 2,
        ((1, 1), 0): 2, ((1, 1), 1): 3}


class Dual:
    def __init__(self, value, gradient=(0, 0)):
        self.value = F(value)
        self.gradient = tuple(F(x) for x in gradient)

    @staticmethod
    def wrap(value):
        return value if isinstance(value, Dual) else Dual(value)

    def __add__(self, other):
        other = self.wrap(other)
        return Dual(self.value + other.value,
                    tuple(a + b for a, b in zip(self.gradient, other.gradient)))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, tuple(-x for x in self.gradient))

    def __sub__(self, other):
        return self + -self.wrap(other)

    def __rsub__(self, other):
        return self.wrap(other) + -self

    def __mul__(self, other):
        other = self.wrap(other)
        return Dual(self.value * other.value,
                    tuple(a * other.value + self.value * b
                          for a, b in zip(self.gradient, other.gradient)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.wrap(other)
        return Dual(self.value / other.value,
                    tuple((a * other.value - self.value * b) / (other.value * other.value)
                          for a, b in zip(self.gradient, other.gradient)))

    def __rtruediv__(self, other):
        return self.wrap(other) / self


def reference(profile, theta, phi):
    """Evaluate an explicit expression, with h built by forward state recursion."""
    theta, phi = Dual(theta, (1, 0)), Dual(phi, (0, 1))

    def evaluate(history, hidden):
        if history in LEAVES:
            return 1 + hidden + theta * phi + F(LEAVES.index(history), 8)
        left = evaluate(history + (0,), (hidden + theta) / 4)
        right = evaluate(history + (1,), (hidden + theta + 1) / 4)
        probability = (1 + phi + hidden) / 4
        if profile == "entropic":
            # These are exp(-V), not V. Fixed kappa=1 and no local reward.
            return (1 - probability) * left + probability * right
        local = F(1, 8) + (hidden + theta * phi) / 16
        fee, c0, c1 = F(1, 32), COST[history, 0], COST[history, 1]
        if profile == "affine":
            discount0 = 1 / (1 + (theta + hidden) / 8)
            discount1 = 1 / (1 + (theta + hidden) / 8 + phi / 16)
            return local + (1 - probability) * (discount0 * left - fee * c0) + \
                probability * (discount1 * right - fee * c1)
        if profile == "implicit":
            gamma, k = (phi + hidden) / 16, (theta + hidden) / 16
            return (local + (1 - probability) * (left + gamma * left * left - fee * c0) +
                    probability * (right + gamma * right * right - fee * c1)) / (1 - k)
        raise ValueError("unknown_profile")

    root = evaluate((), theta / 4)
    gradient = tuple(-x / root.value for x in root.gradient) if profile == "entropic" else root.gradient
    return {"root_witness": root.value, "gradient": gradient,
            "witness_kind": "exp_negative_utility" if profile == "entropic" else "utility"}
