"""Deterministic typed requests; answers come from frozen original Rust."""
import itertools
import random

Q = 1 << 24
L1 = 4 * Q
U64 = (1 << 64) - 1


def vector(rng, size, budget):
    values = [0] * size
    for _ in range(min(size, 5)):
        index = rng.randrange(size)
        value = rng.randint(-budget, budget)
        values[index] += value
        budget -= abs(value)
    return values


def histories():
    result = [[], [(0, [])], [(0, [0] * 257)], [(0, [-(1 << 63)])],
              [(1, [1]), (0, [])], [(1, [1]), (1, [])],
              [(1, [1]), (1, [-(1 << 63)])], [(1, [L1, 1])],
              [(1, [0])] * 1025]
    rng = random.Random(0x504C4153544943)
    for d in [1, 2, 3, 7, 31, 256]:
        for count in [1, 2, 3, 17]:
            result.append([(1, vector(rng, d, L1)) for _ in range(count)])
    for value in [-L1, -5, -3, -1, 0, 1, 3, 5, L1]:
        result.append([(1, [value]), (1, [0]), (1, [0])])
    result.append([(1, [L1 if j == i % 256 else 0 for j in range(256)])
                   for i in range(1024)])
    return result


def groups():
    result = []
    for eligibility, modulator, ep, mp, learning in itertools.product(
            [-L1, -Q - 1, -5, -3, -1, 0, 1, 3, 5, Q + 1, L1],
            [-Q, -Q // 2, 0, Q // 2, Q], [-Q, -Q // 2, Q // 2, Q],
            [-Q, -Q // 2, Q // 2, Q], [1, Q // 2, Q]):
        for cap in [1, L1]:
            result.append(([eligibility], [modulator], [ep], [mp], learning, cap))
    rng = random.Random(0x47524F5550444F54)
    for _ in range(256):
        d, m = rng.randint(1, 256), rng.randint(1, 8)
        result.append((vector(rng, d, L1), [rng.randint(-Q, Q) for _ in range(m)],
                       vector(rng, d, Q), vector(rng, m, Q),
                       rng.randint(0, Q), rng.randint(1, L1)))
    result.append(([L1] + [0] * 255, [Q] * 8, [Q] + [0] * 255,
                   [Q] + [0] * 7, Q, L1))
    return result


def globals_():
    result = []
    for count in [1, 2, 3, 7, 256]:
        for cap in [1, Q - 1, Q, L1]:
            result.extend([
                ([L1] * count, cap), ([-L1] * count, cap),
                ([L1 if i % 2 else -L1 for i in range(count)], cap),
                ([0] * count, cap), ([1] * count, cap), ([-1] * count, cap),
            ])
    rng = random.Random(0x474C4F42414C4C31)
    for _ in range(256):
        result.append(([rng.randint(-L1, L1) for _ in range(rng.randint(1, 256))],
                       rng.randint(1, L1)))
    return result


def oracle_rows(history_cases, group_cases, global_cases):
    rows = []
    for history in history_cases:
        row = [1, len(history)]
        for digest, values in history:
            row += [digest, len(values), *values]
        rows.append(row)
    for eligibility, modulator, ep, mp, learning, cap in group_cases:
        rows.append([2, len(eligibility), len(modulator), 1, learning, cap, L1,
                     *eligibility, *modulator, *ep, *mp])
    for values, cap in global_cases:
        rows.append([3, len(values), cap, *values])
    return rows
