"""Host oracle for native_train.hepta. No reference calls inside the native entry."""
from dataclasses import dataclass
from math import isfinite
from random import Random
from struct import pack, unpack

RATE = 1 / 32


@dataclass(frozen=True)
class WordFrame:
    v: int
    d: int
    weights: tuple
    lessons: tuple = ()
    steps: int = 0
    start: int = 0

    def input(self):
        head = pack("<5Q", self.v, self.d, len(self.lessons), self.steps, self.start)
        rows = b"".join(pack("<2Q", x, y) for x, y in self.lessons)
        return head + pack(f"<{len(self.weights)}d", *self.weights) + rows

    def capacities(self):
        size = 16 * self.v * self.d + 8 * self.steps
        return size, size + 8 * self.d

    def parse(self, result):
        a = 2 * self.v * self.d
        words = unpack(f"<{a}d{self.steps}Q", result)
        return words[:a], words[a:]


def start_weights(v, d, rng):
    return tuple(rng.uniform(-0.25, 0.25) for _ in range(2 * v * d))


def score(w, begin, end, d):
    acc = 0.0
    for i in range(d):
        acc += w[begin + i] * w[end + i]
    return acc


def gradients(w, v, d, x, y):
    # Separate differentiation from updates. Materialize the full gradient here.
    residuals = [score(w, x*d, (v+k)*d, d) + (-1. if k == y else 0.) for k in range(v)]
    g = [0.] * len(w)
    for j in range(d):
        for k, r in enumerate(residuals):
            g[x*d+j] += r * w[(v+k)*d+j]
            g[(v+k)*d+j] = r * w[x*d+j]
    return g


def host(frame):
    v, d, steps = frame.v, frame.d, frame.steps
    n = len(frame.lessons)
    if not (2 <= v <= 64 and 1 <= d <= 16 and n <= 65536 and steps <= 1024 and frame.start < v):
        return 2, None
    if len(frame.weights) != 2*v*d or v*d*(n+steps) > 2097152:
        return 1, None
    w = list(frame.weights)
    if not all(abs(x) <= 4 for x in w):
        return 2, None
    for x, y in frame.lessons:
        if max(x, y) >= v:
            return 2, None
        g = gradients(w, v, d, x, y)
        for a, b in [(x*d, x*d+d), (v*d, 2*v*d)]:
            for i in range(a,b):
                w[i] = w[i] + (-RATE * g[i])
                if abs(w[i]) > 4:
                    return 3, None
    seq = []
    last = frame.start
    for _ in range(steps):
        last = max(range(v), key=lambda k: score(w, last*d, (v+k)*d, d))
        seq.append(last)
    return 0, pack(f"<{2*v*d}d{steps}Q", *w, *seq)


def finite_differences():
    rng = Random(528277)
    worst = [0., 0.]
    counts = [0, 0]
    for v,d in ((2,1), (5,3), (8,8)):
        w = list(start_weights(v, d, rng))
        def loss(x, y):
            total = 0.
            for k in range(v):
                s = sum(w[x*d+j] * w[(v+k)*d+j] for j in range(d))
                total += (s - int(y == k)) ** 2
            return 0.5 * total
        for x in range(v):
            y = (x+1)%v
            g = gradients(w, v, d, x, y)
            step = 2.**-15
            for i, exact in enumerate(g):
                old = w[i]
                w[i] = old + step
                plus = loss(x,y)
                w[i] = old - step
                minus = loss(x,y)
                w[i] = old
                delta = abs((plus - minus)/(2*step) - exact)
                if not isfinite(delta) or delta >= 1.e-9:
                    raise ValueError("gradient did not match")
                side = int(i >= v*d)
                counts[side] += 1
                worst[side] = max(worst[side], delta)
    return dict(coordinates=counts, max_abs_error=worst)


def ring(seed):
    rng = Random(52828000+seed)
    order = list(range(8))
    rng.shuffle(order)
    lessons = tuple(zip(order, order[1:]+order[:1], strict=True))
    return order, lessons, start_weights(8, 8, rng)
