"""Deterministic original-domain corpus, including every integer bit boundary."""
import random
Q = 1 << 24
U64 = (1 << 64) - 1
MIN, MAX = -(1 << 63), (1 << 63) - 1


def frame(operation, a, b, c=0):
    return [1, operation, a & U64, b & U64, c & U64] + [0] * 11


def cases():
    taus = {1, 2, 3, 7, 31, 100, 1000000, 1000000000, U64, U64 - 1, U64 // 2}
    for bit in range(64):
        taus.update(value for value in [(1 << bit) - 1, 1 << bit, (1 << bit) + 1]
                    if 0 < value <= U64)
    for tau in sorted(taus):
        elapsed = {0, 1, U64, U64 - 1, tau // 2}
        for multiplier in [1, 2, 4, 8, 16, 17, 31, 32]:
            for delta in [-1, 0, 1]:
                value = tau * multiplier + delta
                if 0 <= value <= U64:
                    elapsed.add(value)
        for delta in [-1, 0, 1]:
            value = tau // 2 + delta
            if 0 <= value <= U64:
                elapsed.add(value)
        for value in sorted(elapsed):
            yield f"decay/boundary/{tau}/{value}", frame(3, value, tau)
    for value in range(17328665, 17328695):
        yield f"decay/rounded-tail/{value}", frame(3, value, 1000000)
    signed = {MIN, MIN + 1, MIN + 2, MAX, MAX - 1, MAX - 2, 0, 1, -1}
    for bit in range(63):
        for delta in [-1, 0, 1]:
            value = (1 << bit) + delta
            signed.update(candidate for candidate in [value, -value] if MIN <= candidate <= MAX)
    weights = [0, 1, 2, Q // 2 - 1, Q // 2, Q // 2 + 1, Q - 2, Q - 1, Q]
    for value in sorted(signed):
        for weight in weights:
            yield f"weighted/boundary/{value}/{weight}", frame(4, value, weight)
    blends = [MIN, MIN + 1, MIN + 2, -Q - 1, -3, -2, -1, 0, 1, 2, 3, Q + 1,
              MAX - 2, MAX - 1, MAX]
    for previous in blends:
        for observed in blends:
            for weight in weights:
                yield f"blend/boundary/{previous}/{observed}/{weight}", frame(5, previous, observed, weight)
    for bit in range(24):
        for weight in [(1 << bit) - 1, 1 << bit, (1 << bit) + 1]:
            for previous, observed in [(MIN, MAX), (MAX, MIN), (MIN, 0), (MAX, 0), (-1, 2), (1, -2)]:
                yield f"blend/weight-bit/{bit}/{weight}/{previous}/{observed}", frame(5, previous, observed, weight)
    for interval in sorted(taus):
        for elapsed in sorted({0, 1, interval - 1, interval, min(U64, interval + 1), U64}):
            yield f"due/boundary/{interval}/{elapsed}", frame(6, elapsed, interval)
    randomizer = random.Random(0x7265616c74696d65)
    for index in range(4096):
        elapsed, tau = randomizer.getrandbits(64), randomizer.getrandbits(64) or 1
        yield f"decay/full-width-random/{index}", frame(3, elapsed, tau)
        a, b = randomizer.getrandbits(64), randomizer.getrandbits(64)
        weight = randomizer.randrange(Q + 1)
        yield f"weighted/full-width-random/{index}", frame(4, a, weight)
        yield f"blend/full-width-random/{index}", frame(5, a, b, weight)
        if index < 512:
            yield f"due/full-width-random/{index}", frame(6, elapsed, tau)
