"""Native four-root admission and causal purchase accounting. No model data required."""

import argparse
import hashlib
import itertools
import json
import random
from collections import Counter
from pathlib import Path

import contracts
import numpy as np

import executable as ex

COST = (0, 1, 2, 2, 2, 1, 2, 2, 2)


def classify(j, f, s):
    if j == 0:
        return 0 if f == s == 0 else ex.BAD
    first = 1 if j < 5 else 2
    if f == 0:
        return 16 + first if s == 0 else ex.BAD
    if f == 1:
        return 16 if s == 0 else ex.BAD
    if f not in (2, 3):
        return ex.BAD
    follow = j in (4, 8) or (f == 2 and j in (2, 6)) or (f == 3 and j in (3, 7))
    if not follow:
        return 16 + 4 * first if s == 0 else ex.BAD
    return {0: 32 + 4 * first + 3 - first, 1: 32 + 4 * first, 2: 44}.get(s, ex.BAD)


def validate_history(host):
    attempts = Counter()
    for j, n, f, s in itertools.product(
        (*range(11), 2**32 - 1),
        (*range(4), 2**32 - 1),
        (*range(6), 2**32 - 1),
        (*range(5), 2**32 - 1),
    ):
        value = classify(j, f, s) if j < 9 and n == COST[j] else ex.BAD
        got = host.next(j, n, f, s)
        if value != got:
            raise ArithmeticError((j, n, f, s, value, got))
        attempts["invalid" if got == ex.BAD else "valid"] += 1
    rows = np.zeros_like(contracts.UNITS)
    for j, z, a, b in itertools.product(range(9), range(4), range(8), range(8)):
        f = s = 0
        for t in range(3):
            answer = host.next(j, COST[j], f, s)
            if answer == ex.BAD:
                raise ArithmeticError("order rejected")
            cost, action = divmod(answer, 16)
            grant, command = divmod(action, 4)
            if cost != t + int(bool(command)) or cost > COST[j]:
                raise ArithmeticError("amount")
            if not command:
                rows[z, j, grant, cost] += 1
                break
            if command not in (1, 2) or command & grant:
                raise ArithmeticError("repeat")
            if not t:
                f = 1 if a == 0 else 2 + int(bool(z & command))
            elif t == 1:
                s = 1 if b == 0 else 2
        else:
            raise ArithmeticError("nonterminal")
    np.testing.assert_array_equal(rows, contracts.UNITS)
    return dict(attempts), int(rows.sum())


def cases():
    # The full legal u16 population, an empty batch and a u16 row overflow.
    yield [[65535] + [0] * 8 for _ in range(4)]
    yield [[0] * 9 for _ in range(4)]
    yield [[65535, 1] + [0] * 7 for _ in range(4)]
    for j in range(9):
        for b in range(4):
            a = [[0] * 9 for _ in range(4)]
            a[b][j] = 1
            for balance in range(5):
                a[(b + 1) % 4][0] = balance
                yield [row.copy() for row in a]
    rng = random.Random(4572)
    for _ in range(2048):
        arr = [[0] * 9 for _ in range(4)]
        for r in arr:
            for _ in range(rng.randrange(18)):
                r[rng.randrange(9)] += 1
        spare = 2 * sum(
            sum(x * y for x, y in zip(row, COST, strict=True)) for row in arr
        ) - sum(map(sum, arr))
        arr[rng.randrange(4)][0] += max(0, spare + rng.randint(-2, 2))
        yield arr


def validate_admission(host):
    trials = Counter()
    log = hashlib.sha256()
    for table in cases():
        raw = ex.encode(table)
        n = [sum(row) for row in table]
        heads = [v % 65536 for v in n]
        needed = sum(
            sum(t * c for t, c in zip(row, COST, strict=True)) for row in table
        )
        valid = 2 * needed <= sum(n) and heads == n
        trials["feasible" if valid else "infeasible"] += 1
        for b in range(4):
            seq = [k for k, c in enumerate(table[b]) for _ in range(c)]
            for i in (*range(len(seq)), len(seq), 2**32 - 1):
                value = host.admit(raw, b, i, heads)
                want = ex.BAD
                if valid and i < len(seq):
                    j = seq[i]
                    want = 16 * COST[j] + j
                if value != want:
                    raise ArithmeticError((table, b, i, value, want))
                trials["selected" if value != ex.BAD else "rejected"] += 1
                log.update(value.to_bytes(2, "little"))
            other = heads.copy()
            other[b] ^= 1
            if host.admit(raw, (b + 1) % 4, 0, other) != ex.BAD:
                raise ArithmeticError("changed other row")
            trials["changed_group"] += 1
        for b in (4, 2**32 - 1):
            if host.admit(raw, b, 0, heads) != ex.BAD:
                raise ArithmeticError("group range")
            trials["changed_root"] += 1
    for k in (0, 1, 71, 73, 144):
        try:
            host.admit(bytes(k), 0, 0, [0] * 4)
        except ValueError:
            trials["extent_rejected_by_caller"] += 1
        else:
            raise ArithmeticError("extent")
    return dict(trials), log.hexdigest()


def main(dest):
    host = ex.Native(dest)
    history, outcomes = validate_history(host)
    admit, h = validate_admission(host)
    d = {
        "history": history,
        "outcomes": outcomes,
        "assignments": admit,
        "digest": h,
        "sources": {
            p.name: ex.sha(p)
            for p in (Path(__file__), ex.LOCK, Path(contracts.__file__))
        },
    }
    print(d)
    with (ex.HERE / "checked_v1.json").open("x") as f:
        print(json.dumps(d, sort_keys=True), file=f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("dest", type=Path)
    main(**vars(p.parse_args()))
