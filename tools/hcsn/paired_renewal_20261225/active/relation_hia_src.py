"""HIA v9: recover successive token pairs using only final quotes, score ordered words."""

import json
from pathlib import Path

from native_src import Block
from learned_src import entry, length, eq, conj, reject, complete

WIDTH = 10
BASE = 1 << WIDTH
LABELS = 34
COLUMNS = 1 + LABELS
CAP = 3000
LIMIT = 1 << 50
Q = 1 << 36


def book():
    row = json.loads(Path("pair_clock.json").read_text())["baseline"]
    words = row["words"]
    span = row["radius"]
    sep = min(
        max(abs(x - y) for x, y in zip(a, b, strict=True))
        for i, a in enumerate(words)
        for b in words[i + 1 :]
    )
    assert len(words) == 4 and span == (sep - 1) // 2 > 0
    return words, span


def make(priced=True):
    lines = entry("routeprice" if priced else "routeids")
    b = Block(lines, "e")
    stride = 2 * WIDTH * 8 if priced else 8
    z = length(b, b.x)
    t = length(b, b.m)
    n = b.instr("int.div.checked", z, stride)
    rows = b.instr("int.div.checked", t, 8 * COLUMNS)
    ok = conj(
        b,
        b.ge(n, 1),
        b.ge(25, n),
        eq(b, z, b.mul(n, stride)),
        b.ge(rows, 1),
        b.ge(CAP, rows),
        eq(b, t, b.mul(rows, 8 * COLUMNS)),
        eq(b, length(b, b.y), b.mul(8, b.add(LABELS, n))),
    )
    b.branch(ok, ("init", n, rows, 0), ("reject",))
    reject(lines)
    b = Block(lines, "init", "n", "rows", "i")
    n, r, i = b.args
    b.save(i, b.c(0))
    nxt = b.add(i, 1)
    b.branch(b.ge(nxt, LABELS), ("token", n, r, 0, 0), ("init", n, r, nxt))

    b = Block(lines, "token", "n", "rows", "j", "last")
    n, r, j, last = b.args
    if priced:
        b.jump("pair", n, r, j, last, 0, 0, 0)
        b = Block(lines, "pair", "n", "rows", "j", "last", "k", "a", "w")
        n, r, j, last, k, a, w = b.args
        index = b.mul(2, b.add(b.mul(j, WIDTH), k))
        p = b.load(b.x, index)
        q = b.load(b.x, b.add(index, 1))
        quotes, radius = book()
        match = [
            conj(
                b,
                b.ge(p, u - radius),
                b.ge(u + radius, p),
                b.ge(q, v - radius),
                b.ge(v + radius, q),
            )
            for u, v in quotes
        ]

        def either(a, b_):
            return b.instr("bool.or", a, b_, typ="bool")

        valid = either(either(*match[:2]), either(*match[2:]))
        aa = b.add(b.mul(2, a), b.sel(either(match[2], match[3]), 1, 0))
        ww = b.add(b.mul(2, w), b.sel(either(match[1], match[3]), 1, 0))
        b.branch(valid, ("digit", n, r, j, last, b.add(k, 1), aa, ww), ("reject",))
        b = Block(lines, "digit", "n", "rows", "j", "last", "k", "a", "w")
        n, r, j, last, k, a, w = b.args
        b.branch(
            b.ge(k, WIDTH),
            ("validate", n, r, j, last, a, w),
            ("pair", n, r, j, last, k, a, w),
        )
    else:
        b.jump("validate", n, r, j, last, last, b.load(b.x, j))
    b = Block(lines, "validate", "n", "rows", "j", "last", "a", "w")
    n, r, j, last, a, w = b.args
    ok = conj(b, eq(b, last, a), b.ge(w, 1), b.ge(BASE - 1, w))
    b.branch(ok, ("start", n, r, j, last, w), ("reject",))
    b = Block(lines, "start", "n", "rows", "j", "last", "w")
    n, r, j, last, w = b.args
    b.save(b.add(LABELS, j), w)
    b.jump("lookup", n, r, j, last, w, w, 0, r)
    # Binary search over [lo,hi). Read a key only if the interval is nonempty.
    b = Block(lines, "lookup", "n", "rows", "j", "last", "w", "key", "l", "h")
    n, r, j, last, w, key, l, h = b.args
    b.branch(b.ge(l, h), ("advance", n, r, j, last, w), ("read", *b.args))
    b = Block(lines, "read", "n", "rows", "j", "last", "w", "key", "l", "h")
    n, r, j, last, w, key, l, h = b.args
    mid = b.shr(b.add(l, h), 1)
    base = b.mul(mid, COLUMNS)
    obs = b.load(b.m, base)
    go = b.ge(key, obs)
    low = b.sel(go, b.add(mid, 1), l)
    high = b.sel(go, h, mid)
    b.branch(
        eq(b, obs, key),
        ("score", n, r, j, last, w, b.add(base, 1), 0),
        ("lookup", n, r, j, last, w, key, low, high),
    )
    b = Block(lines, "score", "n", "rows", "j", "last", "w", "base", "c")
    n, r, j, last, w, base, c = b.args
    v = b.load(b.m, b.add(base, c))
    good = conj(b, b.ge(LIMIT, v), b.ge(v, b.sub(0, LIMIT)))
    b.branch(good, ("add", *b.args, v), ("reject",))
    b = Block(lines, "add", "n", "rows", "j", "last", "w", "base", "c", "v")
    n, r, j, last, w, base, c, v = b.args
    b.save(c, b.add(b.load(b.y, c), v))
    c1 = b.add(c, 1)
    b.branch(
        b.ge(c1, LABELS),
        ("advance", n, r, j, last, w),
        ("score", n, r, j, last, w, base, c1),
    )
    b = Block(lines, "advance", "n", "rows", "j", "last", "w")
    n, r, j, last, w = b.args
    k = b.add(b.mul(BASE, last), w)
    b.branch(b.ge(last, 1), ("lookup", n, r, j, 0, w, k, 0, r), ("next", n, r, j, w))
    b = Block(lines, "next", "n", "rows", "j", "w")
    n, r, j, w = b.args
    j1 = b.add(j, 1)
    b.branch(b.ge(j1, n), ("done",), ("token", n, r, j1, w))
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    for priced in (True, False):
        Path("routeprice.hepta" if priced else "routeids.hepta").write_text(
            make(priced)
        )
