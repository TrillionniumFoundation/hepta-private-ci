"""Deterministic valid original-domain frames; all expected math comes from Rust."""
import random

Q = 1 << 24
L1 = 4 * Q
U64 = (1 << 64) - 1


def sparse(size, index, value):
    row = [0] * size
    row[index % size] = value
    return row


def spread(size, total, seed):
    rng = random.Random(seed)
    base, extra = divmod(total, size)
    return [(base + int(index < extra)) * rng.choice([-1, 1]) for index in range(size)]


def step(eligibility, modulator, groups, *, processed=0, lag=0, decay=Q,
         learning=Q, group_cap=L1, global_cap=L1, arm=0, sums=None):
    count = len(groups)
    values = [1, 1, count, len(eligibility), len(modulator), processed, lag, decay,
              learning, group_cap, global_cap, arm, 0, 0, 0, 0]
    values += list(eligibility) + list(modulator)
    for ep, mp in groups:
        values += list(ep) + list(mp)
    values += [0] * count if sums is None else list(sums)
    return [value & U64 for value in values]


def finish(sums, processed, group_cap=L1, global_cap=L1):
    return [value & U64 for value in
            [1, 2, len(sums), 0, 0, processed, 0, 0, 0, group_cap, global_cap, 0, 0, 0, 0, 0, *sums]]


def cases():
    for seed in range(769):
        rng = random.Random(seed)
        d, m, g, arm = 1 + seed % 31, 1 + seed % 8, 1 + seed % 17, seed % 4
        g = max(g, 2) if arm == 1 else g
        eligibility = spread(d, [0, 1, Q - 1, Q, L1 - 1, L1][seed % 6], seed)
        modulator = [rng.choice([-Q, -Q + 1, -Q // 2, -1, 0, 1, Q // 2, Q - 1, Q])
                     for _ in range(m)]
        groups = [(spread(d, [1, Q // 2, Q][(seed + index) % 3], seed + 100 + index),
                   spread(m, [1, Q // 2, Q][(seed + index + 1) % 3], seed + 200 + index))
                  for index in range(g)]
        processed = [0, 1, 13, 1023][seed % 4]
        bound = processed * L1
        sums = [rng.choice([-bound, -bound // 2, 0, bound // 2, bound]) for _ in range(g)]
        yield f"mixed/{seed}", step(
            eligibility, modulator, groups, processed=processed, sums=sums, arm=arm,
            lag=[0, 1, 2, 7, 63, 64, 1023, (1 << 64) - 1][seed % 8],
            decay=[0, 1, Q // 2, Q - 1, Q][seed % 5],
            learning=[0, 1, Q // 2, Q - 1, Q][(seed + 2) % 5],
            group_cap=[1, Q // 2, Q, L1][seed % 4],
            global_cap=[1, Q // 4, Q, L1][seed % 4])
    for sign in [-1, 1]:
        for value in [1, 3, 5, Q - 1, Q + 1, L1 - 1]:
            for learning in [1, Q // 2, Q - 1, Q]:
                for decay in [1, Q // 2, Q]:
                    for arm in range(4):
                        yield f"ties/{sign}/{value}/{learning}/{decay}/{arm}", step(
                            [sign * value], [Q // 2], [([Q // 2], [Q]), ([-Q // 2], [Q - 1]), ([Q], [-Q])],
                            learning=learning, decay=decay, lag=1, arm=arm, group_cap=1, global_cap=1)
    for lag in [0, 1, 2, 3, 31, 63, 64, 255, 1023, 1 << 31, 1 << 32, 1 << 63, U64]:
        for decay in [0, 1, Q // 2, Q - 1, Q]:
            for arm in range(4):
                yield f"exponent/{lag}/{decay}/{arm}", step(
                    [L1], [Q, -Q], [([Q], [Q, 0]), ([-Q], [0, Q])],
                    lag=lag, decay=decay, arm=arm)
    for arm in range(4):
        for processed in [0, 1023]:
            groups = [(spread(256, Q, index), spread(8, Q, 1000 + index)) for index in range(256)]
            yield f"maximum/{arm}/{processed}", step(
                spread(256, L1, 7), [Q, -Q] * 4, groups, processed=processed,
                sums=[processed * L1 * (-1 if index % 2 else 1) for index in range(256)],
                lag=U64, decay=Q - 1, arm=arm)
    for g in [1, 2, 3, 17, 256]:
        for processed in [0, 1, 2, 1024]:
            bound = processed * L1
            sums = [[-bound, -bound // 2, 0, bound // 2, bound][index % 5] for index in range(g)]
            for cap in [1, Q // 2, Q, L1]:
                for global_cap in [1, Q // 4, Q, L1]:
                    yield f"projection/{g}/{processed}/{cap}/{global_cap}", finish(sums, processed, cap, global_cap)
    for alternate in [False, True]:
        groups = [([Q], [Q]), ([-Q], [Q])]
        for index in range(1024):
            sign = -1 if alternate and index % 2 else 1
            previous = (index % 2 if alternate else index) * L1
            yield f"chain-{int(alternate)}/{index}", step(
                [sign * L1], [Q], groups, processed=index, sums=[previous, -previous])
        last = 0 if alternate else 1024 * L1
        yield f"chain-{int(alternate)}/final", finish([last, -last], 1024)
