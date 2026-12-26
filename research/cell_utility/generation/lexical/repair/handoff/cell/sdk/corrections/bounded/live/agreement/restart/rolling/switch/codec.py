"""Exact ternary source coding. Not encryption. Record boundaries are supplied by the host."""
from math import log2
from prefix import Q
from stream_owner import require

SCALE = 8*Q
NATIVE, PLAIN, POOLED, FIXED, PACKED = range(5)
TAGS = ("native", "plain", "pooled", "fixed", "packed")


def model(kind, native, counts):
    require(kind in range(len(TAGS)), "codec type")
    if kind == NATIVE:
        return native
    if kind == PACKED:
        return None
    if kind == FIXED:
        return (Q//2,)*5
    if kind == POOLED:
        counts = [list(map(sum, zip(*counts)))]*5
    return [((b+1)*Q+(a+b+2)//2)//(a+b+2) for a, b in counts]


def context(previous, depth):
    return previous + (2 if depth > 1 else 0)


def intervals(p):
    require(type(p) is int and 0 < p < Q, "nondegenerate predictor")
    return 0, SCALE-8*p, SCALE-p, SCALE


def rows(windows):
    for window in windows:
        require(len(window) <= 64 and all(v in (1, 2) for v in window), "batch category")
        previous = 0
        for depth, value in enumerate((*window, 0)):
            yield context(previous, depth), value
            previous = value


def shortest(left, right, bits):
    # The residue is the smallest integer m with m / 256^n in [left,right)/2^bits.
    def residue(n):
        shift = bits-8*n
        if shift < 0:
            return left << -shift
        point = (left+(1 << shift)-1) >> shift
        return point if (point << shift) < right else None
    lo, hi = -1, (bits+7)//8
    while hi-lo > 1:
        middle = (lo+hi)//2
        if residue(middle) is None:
            lo = middle
        else:
            hi = middle
    return residue(hi).to_bytes(hi, "big")


def encode(windows, values):
    require(1 <= len(windows) <= 256, "trial windows")
    if values is None:
        data = bytearray()
        for i, (_, symbol) in enumerate(rows(windows)):
            if i % 4 == 0:
                data.append(0)
            data[-1] |= symbol << (6-2*(i % 4))
        return bytes(data)
    left, right, bits = 0, 1, 0
    for cell, symbol in rows(windows):
        edges = intervals(values[cell])
        length = right-left
        left, right = ((left << 27)+length*edges[symbol], (left << 27)+length*edges[symbol+1])
        bits += 27
    return shortest(left, right, bits)


def decode(count, packet, values):
    require(1 <= count <= 256, "trial count")
    n, d = int.from_bytes(packet, "big"), 1 << (8*len(packet))
    data, current, previous = [], [], 0
    for i in range(count*65):
        if values is None:
            require(i < len(packet)*4, "short packet")
            y = (packet[i//4] >> (6-2*(i % 4))) & 3
            require(y < 3, "unknown symbol")
        else:
            edges = intervals(values[context(previous, len(current))])
            scaled = n << 27
            y = int(scaled >= d*edges[1])+int(scaled >= d*edges[2])
            n, d = scaled-d*edges[y], d*(edges[y+1]-edges[y])
            require(0 <= n < d, "outside interval")
        if y:
            require(len(current) < 64, "missing reply")
            current.append(y)
        else:
            data.append(tuple(current))
            current = []
            if len(data) == count:
                require(encode(data, values) == packet, "noncanonical payload")
                return tuple(data)
        previous = y
    raise ValueError("unterminated packet")


def measure(windows, values):
    loss = wrong = bits = 0
    actions = []
    for cell, y in rows(windows):
        p = values[cell]
        choices = intervals(p)
        loss += (p-Q*int(y > 0))**2
        bits += 27-log2(choices[y+1]-choices[y])
        actions.append(int(p > Q//2))
        wrong += actions[-1] != int(y > 0)
    return dict(wrong=wrong, brier_numerator=loss, ideal_bits=bits,
                decisions=len(actions), prepared=sum(actions)), actions
