"""HIA code generation for cold history boxes and interval matrix multiplication."""

from pathlib import Path
from native_src import Block
from compact_src import price
from learned_src import entry, length, eq, conj, reject, complete
from guard_table import Q, N, OFF, LENGTH

WIDTH = 192
CLASSES = 20
STRIDE = 385
EXTRA = 288 * Q + 1
MAX_ROWS = 128


def bounds():
    lines = entry("fire_box")
    b = Block(lines, "e")
    size = length(b, b.x)
    rows = b.instr("int.div.checked", size, WIDTH * 2)
    n = b.mul(rows, WIDTH)
    ok = conj(
        b,
        b.ge(rows, 1),
        b.ge(MAX_ROWS, rows),
        eq(b, size, b.mul(n, 2)),
        eq(b, length(b, b.m), 8 * LENGTH),
        eq(b, length(b, b.y), b.mul(n, 32)),
    )
    b.branch(ok, ("frame", 0, n, 0, 0, 0, 0), ("reject",))
    reject(lines)
    b = Block(lines, "frame", "i", "n", "ulo", "uhi", "vlo", "vhi")
    i, n, a, c, p, q = b.args
    k = price(b, b.mul(i, 2))
    b.branch(b.ge(N, k), ("lookup", *b.args, k), ("reject",))
    b = Block(lines, "lookup", "i", "n", "ulo", "uhi", "vlo", "vhi", "k")
    i, n, a, c, p, q, k = b.args
    x, y, lo, hi = [b.load(b.m, b.add(b.mul(4, k), j)) for j in range(4)]

    def peak(j):
        return b.load(b.m, b.add(OFF, j))

    def extra(u, v, w):
        r = b.add(u, v)
        return b.sum(
            peak(w),
            b.sub(peak(b.add(w, v)), peak(v)),
            b.sub(peak(b.add(w, r)), peak(r)),
        )

    lower = b.sub(extra(c, q, x), 4)
    upper = b.add(extra(a, p, y), 4)
    l = b.sel(b.ge(lower, 0), lower, 0)
    r = b.sel(b.ge(y, 1), upper, 0)
    for j, v in enumerate([lo, hi, l, r]):
        b.save(b.add(b.mul(4, i), j), v)
    j = b.add(i, 1)
    fresh = eq(b, b.instr("bit.and", j, 15), 0)
    next_state = [b.sel(fresh, 0, v) for v in (p, q, x, y)]
    b.branch(b.ge(j, n), ("done",), ("frame", j, n, *next_state))
    return complete(lines, Block(lines, "done"))


def scores():
    lines = entry("fire_scores")
    b = Block(lines, "e")
    size = length(b, b.x)
    rows = b.instr("int.div.checked", size, WIDTH * 32)
    count = b.mul(rows, CLASSES)
    ok = conj(
        b,
        b.ge(rows, 1),
        b.ge(MAX_ROWS, rows),
        eq(b, size, b.mul(rows, WIDTH * 32)),
        eq(b, length(b, b.m), 8 * STRIDE * CLASSES),
        eq(b, length(b, b.y), b.mul(count, 16)),
    )
    b.branch(ok, ("start", 0, count), ("reject",))
    reject(lines)
    b = Block(lines, "start", "id", "n")
    ix, n = b.args
    row = b.instr("int.div.checked", ix, CLASSES)
    label = b.sub(ix, b.mul(row, CLASSES))
    model = b.mul(label, STRIDE)
    bias = b.load(b.m, model)
    b.jump(
        "cell",
        ix,
        n,
        b.mul(row, 4 * WIDTH),
        b.add(model, 1),
        0,
        b.sub(bias, EXTRA),
        b.add(bias, EXTRA),
    )
    b = Block(lines, "cell", "id", "n", "row", "coef", "j", "low", "high")
    ix, n, row, coef, j, low, high = b.args
    k = b.add(row, b.mul(4, j))
    a, c, d, e = [b.load(b.x, b.add(k, t)) for t in range(4)]
    good = conj(
        b, b.ge(a, 0), b.ge(c, a), b.ge(Q, c), b.ge(d, 0), b.ge(e, d), b.ge(2 * Q, e)
    )
    b.branch(good, ("mul", *b.args, a, c, d, e), ("reject",))
    b = Block(
        lines, "mul", "id", "n", "row", "coef", "j", "low", "high", "a", "c", "d", "e"
    )
    ix, n, row, coef, j, low, high, a, c, d, e = b.args
    pos = b.add(coef, b.mul(2, j))
    w = b.load(b.m, pos)
    z = b.load(b.m, b.add(pos, 1))
    wp = b.ge(w, 0)
    zp = b.ge(z, 0)
    lo = b.sum(low, b.mul(w, b.sel(wp, a, c)), b.mul(z, b.sel(zp, d, e)))
    hi = b.sum(high, b.mul(w, b.sel(wp, c, a)), b.mul(z, b.sel(zp, e, d)))
    j1 = b.add(j, 1)
    b.branch(
        b.ge(j1, WIDTH), ("save", ix, n, lo, hi), ("cell", ix, n, row, coef, j1, lo, hi)
    )
    b = Block(lines, "save", "id", "n", "lo", "hi")
    ix, n, lo, hi = b.args
    b.save(b.mul(2, ix), lo)
    b.save(b.add(b.mul(2, ix), 1), hi)
    nxt = b.add(ix, 1)
    b.branch(b.ge(nxt, n), ("done",), ("start", nxt, n))
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    Path("fire_box.hepta").write_text(bounds())
    Path("fire_scores.hepta").write_text(scores())
