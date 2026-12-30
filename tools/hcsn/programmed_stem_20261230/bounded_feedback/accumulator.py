"""Four expert weights, two Q24 limbs each. No training or execution authority."""
from dataclasses import dataclass

Q = 1 << 24
D = Q * Q
K = D * Q
F = D // 256
TAU = 9 * K // 10
UNIFORM = (D // 4,) * 4


def require(condition):
    if not condition:
        raise ValueError("invalid fixed-share state or protocol")


def _word(n, limit):
    require(type(n) is int and 0 <= n <= limit)


class LocalHIA:
    """Pin the original Linux x86-64 ABI, without a growing call counter."""
    __slots__ = ('multiply', 'excess')

    def __init__(self):
        from hia_feedback.native import _load
        self.multiply = _load('mass_q24', 3)
        self.excess = _load('gate_q48', 2)

    def product(self, w, p):
        _word(w, D)
        _word(p, Q)
        hi, lo = divmod(w, Q)
        return (self.multiply(hi, p, 0) << 24) + self.multiply(lo, p, 0)

    def decision(self, score):
        _word(score, K)
        hi, lo = divmod(score, Q)
        th, tl = divmod(TAU, Q)
        upper = self.excess(hi, th)
        lower = self.excess(lo, tl)
        return upper > 0 or (hi == th and lower > 0)


def normalize(masses, share=True):
    """Hamilton apportionment. At most 120 unsigned bits before division."""
    require(len(masses) == 4 and all(type(v) is int and v >= 0 for v in masses))
    total = sum(masses)
    require(0 < total < K and type(share) is bool)
    scaled = (tuple((total + 252 * m) << 40 for m in masses)
              if share else tuple(m << 48 for m in masses))
    require(max(scaled) < 1 << 120)
    q, r = zip(*(divmod(z, total) for z in scaled))
    order = sorted(range(4), key=lambda i: (-r[i], i))
    extra = order[:D - sum(q)]
    result = tuple(n + (i in extra) for i, n in enumerate(q))
    require(sum(result) == D and min(result) >= (F if share else 0))
    return result


def certified(score):
    """Sufficient for the same decision as exact fixed share on these Q24 inputs."""
    _word(score, K)
    return abs(10 * score - 9 * K) * (2 * (F - 1)) > 1270 * K


def certified_decision(score):
    """None indicates numerical ambiguity only, never authorizes a real action."""
    return (score > TAU) if certified(score) else None


@dataclass(slots=True)
class Accumulator:
    """The caller manages event IDs. One outstanding prediction, never a history."""
    kernel: object
    share: bool = True
    weights: tuple = UNIFORM
    _pending: tuple | None = None

    def __post_init__(self):
        require(type(self.share) is bool and self._pending is None)
        require(type(self.weights) is tuple and len(self.weights) == 4)
        require(all(type(w) is int and w >= (F if self.share else 0) for w in self.weights))
        require(sum(self.weights) == D)

    def checkpoint(self):
        """Idle shared model only. Four unsigned 48-bit words in big-endian order."""
        require(self.share and self._pending is None)
        return b''.join(w.to_bytes(6, 'big') for w in self.weights)

    @classmethod
    def restore(cls, kernel, data):
        require(type(data) is bytes and len(data) == 24)
        values = tuple(int.from_bytes(data[j:j+6], 'big') for j in range(0, 24, 6))
        return cls(kernel, True, values)

    def split(self, inherit):
        require(type(inherit) is bool and self._pending is None)
        return Accumulator(self.kernel, self.share, self.weights if inherit else UNIFORM)

    def predict(self, token, same, probs):
        _word(token, (1 << 64) - 1)
        require(self._pending is None and type(same) is bool and len(probs) == 4)
        require(all(type(p) is int and (0 < p < Q if same else p == 0) for p in probs))
        products = tuple(self.kernel.product(w, p) for w, p in zip(self.weights, probs))
        score = sum(products)
        action = self.kernel.decision(score)
        self._pending = (token, same, products)
        return score, action

    def reveal(self, token, label):
        _word(token, (1 << 64) - 1)
        _word(label, 1)
        require(self._pending is not None)
        expected, same, products = self._pending
        require(token == expected and (same or label == 0))
        if same:
            masses = (products if label else tuple((w << 24) - m
                      for w, m in zip(self.weights, products)))
            self.weights = normalize(masses, self.share)
        self._pending = None
