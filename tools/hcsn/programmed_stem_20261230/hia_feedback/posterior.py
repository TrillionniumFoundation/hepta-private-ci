"""Q24 expert feedback. Only research data, with labels revealed after prediction."""
from dataclasses import dataclass
import math


Q = 1 << 24
S = Q * Q
TAU = (9 * S) // 10


def require(condition):
    if not condition:
        raise ValueError("invalid HIA feedback state or observation")


def simplex(mass):
    """Normalize at readout only. Ties in largest remainder favor earlier experts."""
    require(len(mass) == 4 and all(type(v) is int and v >= 0 for v in mass))
    total = sum(mass)
    require(total > 0)
    quotient, remainder = zip(*(divmod(v * Q, total) for v in mass))
    order = sorted(range(4), key=lambda i: -remainder[i])
    extra = set(order[:Q - sum(quotient)])
    return tuple(v + (i in extra) for i, v in enumerate(quotient))


def readout(kernel, weights, probs, threshold=TAU):
    """Q24 weights and probabilities. Returns Q48 score and positive excess."""
    require(len(weights) == len(probs) == 4 and sum(weights) == Q)
    score = 0
    for w, p in zip(weights, probs):
        score = kernel.mass(w, p, 1, score)
    return score, kernel.gate(score, threshold)


def q24_output(score):
    """Host conversion for Q24 clients. Never feed this rounded word back to the gate."""
    require(type(score) is int and 0 <= score <= S)
    high, low = divmod(score, Q)
    return high + int(2 * low > Q or (2 * low == Q and high % 2))


def wide_product(kernel, numerator, p, y):
    """Multiply an unbounded integer by a Q24 likelihood via 24-bit HIA limbs."""
    require(type(numerator) is int and numerator >= 0)
    total = 0
    bits = 0
    while numerator:
        numerator, limb = divmod(numerator, Q)
        total += kernel.mass(limb, p, y, 0) << bits
        bits += 24
    return total


@dataclass
class Mixer:
    """Second level only. The host supplies four causal experts from feedback.Editor."""
    kernel: object
    wide: bool = True
    mass: tuple = (Q // 4,) * 4
    step: int = 0
    pending: tuple | None = None

    def split(self, inherit):
        require(self.pending is None)
        child = Mixer(self.kernel, self.wide, step=self.step)
        if inherit:
            child.mass = self.mass  # immutable, replaced wholesale at reveal
        return child

    def predict(self, same, probabilities):
        require(self.pending is None and len(probabilities) == 4)
        require(all(math.isfinite(p) and 0 <= p <= 1 for p in probabilities))
        p = tuple(round(float(v) * Q) for v in probabilities)
        require(all(0 < v < Q for v in p) if same else not any(probabilities))
        result = readout(self.kernel, simplex(self.mass), p)
        self.pending = (bool(same), p)
        return result

    def reveal(self, step, y):
        require(self.pending is not None and type(y) is int and y in (0, 1) and step == self.step)
        same, p = self.pending
        require(same or y == 0)
        if same:
            if self.wide:
                self.mass = tuple(wide_product(self.kernel, w, x, y) for w, x in zip(self.mass, p))
            else:
                self.mass = simplex(tuple(self.kernel.mass(w, x, y, 0) for w, x in zip(self.mass, p)))
        self.pending = None
        self.step += 1
