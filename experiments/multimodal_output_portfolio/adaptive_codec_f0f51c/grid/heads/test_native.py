"""Independent state-space checks of HIA admission, purchases and selected heads."""

import argparse
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np

import menu
import native_heads

BAD = 65535


def expected(j, held, f, s):
    if j >= len(menu.RULES) or held != menu.COST[j] or f > 3 or s > 2:
        return BAD
    tree = menu.RULES[j]
    if not tree.first:
        if f or s:
            return BAD
        return 256 * held + tree.low * 16
    if not f or f == 1:
        if s:
            return BAD
        return 256 + (0 if f else tree.first)
    option = tree.after_success(f - 2)
    if option != menu.MORE:
        if s:
            return BAD
        return 256 * (1 + int(bool(option))) + 16 * option + 4 * tree.first
    seen = 3 if s == 2 else tree.first
    order = 0 if s else 3 - tree.first
    return 512 + 4 * seen + order


def paths(api):
    tests = Counter()
    for j, count, f, s in itertools.product(
        (*range(85), 2**32 - 1), (*range(4), 2**32 - 1),
        (*range(6), 2**32 - 1), (*range(4), 2**32 - 1)
    ):
        code = api.step(j, count, f, s)
        if code != expected(j, count, f, s):
            raise ArithmeticError(("state", j, count, f, s, code))
        tests["accepted" if code != BAD else "refused"] += 1
    hist = np.zeros_like(menu.UNITS)
    for j, z, a, b in itertools.product(range(83), range(4), range(8), range(8)):
        f = s = known = 0
        for n in range(3):
            value = api.step(j, menu.COST[j], f, s)
            if value == BAD:
                raise ArithmeticError("unexpected rejection")
            charge, tag = divmod(value, 256)
            heads, codes = divmod(tag, 16)
            visible, order = divmod(codes, 4)
            if (
                visible != known or order not in (0, 1, 2)
                or bool(order & visible) or (heads and order)
                or charge != n + heads.bit_count() + int(bool(order))
                or charge > menu.COST[j]
            ):
                raise ArithmeticError("payment and disclosure")
            if not order:
                hist[z, j, menu.EVENTS.index((visible, heads, n))] += 1
                break
            if not n:
                if a:
                    known |= order
                    f = 2 + int(bool(order & z))
                else:
                    f = 1
            elif n == 1:
                s = 2 if b else 1
                if b:
                    known |= order
        else:
            raise ArithmeticError("path did not end")
    np.testing.assert_array_equal(hist, menu.UNITS)
    return dict(tests), int(hist.sum())


def examples():
    yield [[65535] + [0] * 82 for _ in range(4)]
    yield [[65535, 1] + [0] * 81 for _ in range(4)]
    yield [[0] * 83 for _ in range(4)]
    for j, b, k in itertools.product(range(83), range(4), range(3)):
        a = np.zeros((4, 83), dtype=int)
        a[b,j] = 1
        a[(b+1)%4,0] = k
        yield a.tolist()
    rng = np.random.default_rng(78711)
    for i in range(512):
        a = np.zeros((4, 83), dtype=int)
        np.add.at(a, (rng.integers(4, size=37), rng.integers(83, size=37)), 1)
        a[i%4,0] = max(0, int((a @ menu.COST).sum())-37+(i%5-2))
        yield a.tolist()


def admission(api):
    checks = Counter()
    h = hashlib.sha256()
    for table in examples():
        data = native_heads.pack(table)
        count = list(map(sum,table))
        cost = sum(sum(a*b for a,b in zip(row,menu.COST,strict=True)) for row in table)
        sizes = [n & 65535 for n in count]
        valid = sizes == count and cost <= sum(count)
        checks["feasible" if valid else "infeasible"] += 1
        for b, row in enumerate(table):
            seq = [i for i,v in enumerate(row) for _ in range(v)]
            for slot in (*range(count[b]), count[b], 2**32 - 1):
                code = api.admit(data,b,slot,sizes)
                target = BAD
                if valid and slot < len(seq):
                    j = seq[slot]
                    target = 256*menu.COST[j]+j
                if code != target:
                    raise ArithmeticError(("assignment", b, slot, target, code))
                h.update(code.to_bytes(2, "little"))
                checks["reject" if code == BAD else "choose"] += 1
            wrong = sizes.copy()
            wrong[b] ^= 1
            if api.admit(data,(b+2)%4,0,wrong) != BAD:
                raise ArithmeticError("mutated totals")
            checks["mutated"] += 1
        for b in (4, 2**32 - 1):
            if api.admit(data,b,0,sizes) != BAD:
                raise ArithmeticError("group")
            checks["out_of_range"] += 1
    for k in (0, 1, 72, 663, 665, 1328):
        try:
            api.admit(bytes(k), 0, 0, [0]*4)
        except ValueError:
            checks["extent"] += 1
        else:
            raise ArithmeticError("invalid size")
    return dict(checks), h.hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    api = native_heads.Native(args.directory)
    steps, events = paths(api)
    results, digest = admission(api)
    print(json.dumps({
        "steps": steps, "outcomes": events, "admission": results, "digest": digest,
    }, indent=2))
