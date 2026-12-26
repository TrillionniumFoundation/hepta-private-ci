"""Calls receive a short word only if prepared. The parallel escape always uses two bits."""
from itertools import combinations

from host.native_cell.owner import expected
from prefix import Q
from stream_owner import require
from generation.lexical.repair.handoff.cell.sdk.corrections.bounded.live.agreement.restart.rolling.switch.codec import rows


MODELS = ("L", "C", "F", "J", "G", "H", "pool", "half", "always")
ARMS = (*MODELS, "plain")
PAIRS = tuple(combinations(MODELS, 2))
NEEDS = ("L", "C", "F", "J", "LCF", "LCF", "J", "L", "L", "L")


def add(base, other):
    return [[x+a, y+b] for (x, y), (a, b) in zip(base, other, strict=True)]


def votes(windows):
    out = [[0, 0] for _ in range(5)]
    for state, category in rows(windows):
        out[state][int(category != 0)] += 1
    return out


def plans(tables):
    for q, counts in tables.values():
        require(q == expected(counts), "ordinary counts differ")
    (l, base), (c, local), (f, foreign), (j, joined) = (tables[k] for k in "LCFJ")
    support = []
    for i, ((a, b), (x, y), (u, v)) in enumerate(zip(base, local, foreign, strict=True)):
        require(x >= a and u >= a and y >= b and v >= b, "impossible delta")
        require(joined[i] == [x+u-a, y+v-b], "different joint refit")
        support.append(x+y > a+b)
        for branch in (local, foreign, joined):
            no, yes = branch[i]
            require((expected([branch[i]])[0] > Q//2) == (yes > no), "quantized threshold")
    gate = [c[i] if supported else f[i] for i, supported in enumerate(support)]
    reverse = [f[i] if supported else c[i] for i, supported in enumerate(support)]
    pool = expected([[sum(col) for col in zip(*joined)]])
    return dict(L=l, C=c, F=f, J=j, G=gate, H=reverse, pool=pool*5, half=[Q//2]*5,
                always=[Q]*5, plain=None), support


def decision(q):
    return int(q > Q//2)


def bitmask(values, state):
    require(type(state) is int and 0 <= state < 5, "state")
    return sum(decision(values[k][state]) << i for i, k in enumerate(MODELS))


def payload(windows, q):
    z = bits = 0
    require(0 < len(windows) <= 256, "number of windows")
    for state, y in rows(windows):
        if q is None:
            width, word = 2, y
        elif y == decision(q[state]):
            width, word = 1, 0
        else:
            width, word = 2, 2+int(y == 2)
        z = (z << width)+word
        bits += width
    return (z << (-bits % 8)).to_bytes((bits+7)//8, "big"), bits


def decode(windows, data, q):
    require(0 < windows <= 256, "window count")
    bits = ((b >> i) & 1 for b in data for i in range(7, -1, -1))

    def read():
        b = next(bits, None)
        require(b is not None, "truncated prefetch code")
        return b

    completed = []
    for _ in range(windows):
        seen = []
        for _ in range(65):
            state = seen[-1]+2*int(len(seen) > 1) if seen else 0
            if q is None:
                y = 2*read()+read()
                require(y < 3, "unknown symbol")
            else:
                prepared = decision(q[state])
                y = prepared if read() == 0 else 2 if read() else 1-prepared
            if y == 0:
                completed.append(tuple(seen))
                break
            seen.append(y)
        else:
            raise ValueError("too many calls")
    require(payload(completed, q)[0] == data, "noncanonical padding")
    return tuple(completed)
