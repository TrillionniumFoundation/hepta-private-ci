"""V5 finite-state transducer. Import with the engine directory on sys.path."""
from dataclasses import dataclass
from math import isfinite

from bounded_feedback.accumulator import D, K, Q, LocalHIA, require


PRIOR = (5, 1, 1, 1)
FLAT = (2, 2, 2, 2)
CONFIG = {'inherit': (PRIOR, True), 'stay': (PRIOR, False),
          'flat_share': (FLAT, True), 'original': (FLAT, False),
          'reset': (PRIOR, True)}
F = D // 512
FRAME_SIZE = 931


def initial(k):
    return tuple(x * (D // 8) for x in k)


def advance(kernel, w, p, label, k, share):
    m = tuple(kernel.product(a, b if label else Q-b) for a, b in zip(w, p))
    total = sum(m)
    require(0 < total < K)
    scaled = (tuple((504 * x + b * total) << 39 for x, b in zip(m, k)) if share
              else tuple(x << 48 for x in m))
    require(max(scaled) < 1 << 120)
    quotient, residual = zip(*(divmod(x, total) for x in scaled))
    extra = sorted(range(4), key=lambda i: (-residual[i], i))[:D-sum(quotient)]
    result = tuple(x + int(j in extra) for j, x in enumerate(quotient))
    require(sum(result) == D)
    require(not share or all(a >= F*b for a, b in zip(result, k)))
    return result


@dataclass(frozen=True, slots=True)
class Readout:
    index: int
    experts: tuple
    ticks: tuple
    scores: dict
    decisions: dict


class _Lane:
    __slots__ = ('count', 'weights', 'pending')

    def __init__(self):
        self.count = bytearray(32)
        self.weights = {name: initial(k) for name, (k, _) in CONFIG.items()}
        self.pending = None

    def split(self):
        require(self.pending is None)
        child = _Lane()
        child.count[:] = self.count
        child.weights = self.weights.copy()  # Immutable tuples, replaced at each update.
        child.weights['reset'] = initial(PRIOR)
        return child

    def score(self, kernel, t, obs):
        same, key, prior, uv = obs
        require(self.pending is None)
        if same:
            missed, hit = self.count[2*key:2*key+2]
            raw = (prior, uv, .5, (4*prior+hit)/(4+hit+missed))
            v = tuple(min(.9999, max(.0001, x)) for x in raw)
        else:
            v = (0.,)*4
        p = tuple(round(x * Q) for x in v)
        scores = {name: sum(kernel.product(a, b) for a, b in zip(w, p))
                  for name, w in self.weights.items()}
        for name, tick in (('static', p[0]), ('conservative', p[1]), ('local', p[3]),
                           ('matched', round(.9999*Q) if same else 0), ('never', 0)):
            scores[name] = kernel.product(D, tick)
        decisions = {name:kernel.decision(x) for name, x in scores.items()}
        self.pending = (t, key, p)
        return Readout(t, v, p, scores, decisions)

    def reveal(self, kernel, packet):
        require(self.pending is not None and type(packet) is tuple and len(packet) == 2)
        index, y = packet
        prev, key, p = self.pending
        require(type(index) is int and index == prev and type(y) is int and y in (0, 1))
        require(any(p) or not y)
        if any(p):
            self.weights = {name:advance(kernel, self.weights[name], p, y, *params)
                            for name, params in CONFIG.items()}
            self.count[2*key+y] += 1
        self.pending = None


class Delayed:
    """Feed exactly 250 observations, then drain five delayed labels. One session."""
    __slots__ = ('kernel', 'cursor', 'lanes')

    def __init__(self, kernel=None):
        self.kernel = LocalHIA() if kernel is None else kernel
        self.cursor = 0
        self.lanes = [_Lane() for _ in range(5)]

    def step(self, observation, packet=None):
        t = self.cursor
        require(t < 255)
        if t < 250:
            require(type(observation) is tuple and len(observation) == 4)
            same, key, prior, uv = observation
            require(type(same) is bool and type(key) is int and 0 <= key < 16)
            require(all(type(x) is float and isfinite(x) and 0 <= x <= 1 for x in (prior, uv)))
        else:
            require(observation is None)
        lane = self.lanes[t % 5]
        if t < 5:
            require(packet is None)
        else:
            lane.reveal(self.kernel, packet)
        if 125 <= t < 130:
            lane = self.lanes[t % 5] = lane.split()
        result = lane.score(self.kernel, t, observation) if t < 250 else None
        self.cursor += 1
        return result

    def frame(self):
        """Fixed-size encoding, excluding fixed code and the externally supplied observation."""
        buf = bytearray([self.cursor])
        for lane in self.lanes:
            buf.extend(lane.count)
            for name in CONFIG:
                for word in lane.weights[name]:
                    buf.extend(word.to_bytes(7, 'big'))
            index, key, p = lane.pending or (255, 255, (0,)*4)
            buf.extend((index, key))
            for v in p:
                buf.extend(v.to_bytes(3, 'big'))
        require(len(buf) == FRAME_SIZE)
        return bytes(buf)

    @classmethod
    def restore(cls, data, kernel=None):
        """Trusted replay checkpoints only. Structural validation does not authenticate them."""
        require(type(data) is bytes and len(data) == FRAME_SIZE)
        obj = cls(kernel)
        obj.cursor = data[0]
        missing = {j%5:j for j in range(max(0, obj.cursor-5), min(obj.cursor, 250))}
        offset = 1
        for i, lane in enumerate(obj.lanes):
            lane.count[:] = data[offset:offset+32]
            offset += 32
            require(sum(lane.count) <= len(range(i, obj.cursor-5, 5)))
            for name, (k, share) in CONFIG.items():
                w = tuple(int.from_bytes(data[j:j+7], 'big') for j in range(offset, offset+28, 7))
                require(sum(w) == D and (not share or all(a >= b*F for a,b in zip(w, k))))
                lane.weights[name] = w
                offset += 28
            index, key = data[offset:offset+2]
            offset += 2
            p = tuple(int.from_bytes(data[j:j+3], 'big') for j in range(offset, offset+12, 3))
            offset += 12
            if i in missing:
                require(index == missing[i] and key < 16)
                require(not any(p) or (all(1678 <= x <= Q-1678 for x in p) and p[2] == Q//2))
                lane.pending = (index, key, p)
            else:
                require(index == key == 255 and not any(p))
        return obj
