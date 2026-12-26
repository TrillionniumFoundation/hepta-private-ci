"""Generate a Pythia token-embedding detector returning only two cold-start price levels."""

from pathlib import Path
from native_src import Block
from learned_src import entry, length, eq, conj, reject, complete

D = 128
Q = 1 << 14
LOWER = Q * Q // 10
PRICE = 1 << 30


def generate():
    lines = entry("keyprice")
    b = Block(lines, "e")
    size, m = length(b, b.x), length(b, b.m)
    n = b.instr("int.div.checked", size, D * 8)
    k = b.instr("int.div.checked", m, D * 8)
    ok = conj(
        b,
        b.ge(n, 1),
        b.ge(128, n),
        eq(b, size, b.mul(n, D * 8)),
        b.ge(k, 1),
        b.ge(64, k),
        eq(b, m, b.add(b.mul(k, D * 8), 16)),
        eq(b, length(b, b.y), b.mul(n, 8)),
    )
    b.branch(ok, ("begin", n, k), ("reject",))
    reject(lines)
    b = Block(lines, "begin", "n", "k")
    n, k = b.args
    lo, hi = b.load(b.m, 0), b.load(b.m, 1)
    b.branch(
        conj(b, b.ge(lo, PRICE), b.ge(hi, b.add(lo, 1)), b.ge(2 * PRICE, hi)),
        ("frame", 0, n, k, lo, hi, lo),
        ("reject",),
    )
    b = Block(lines, "frame", "t", "n", "k", "lo", "hi", "current")
    t, n, k, lo, hi, last = b.args
    start = b.add(t, 1)
    pos = b.mul(b.sub(start, k), D)
    b.branch(
        b.ge(start, k),
        ("distance", t, n, k, lo, hi, last, pos, 0, 0),
        ("commit", t, n, k, lo, hi, last),
    )
    b = Block(
        lines, "distance", "t", "n", "k", "lo", "hi", "current", "pos", "i", "sum"
    )
    t, n, k, lo, hi, last, pos, i, total = b.args
    p = b.load(b.x, b.add(pos, i))
    m = b.load(b.m, b.add(2, i))
    ok = conj(b, b.ge(Q, p), b.ge(p, -Q), b.ge(Q, m), b.ge(m, -Q))
    b.branch(ok, ("acc", t, n, k, lo, hi, last, pos, i, total, p, m), ("reject",))
    b = Block(
        lines,
        "acc",
        "t",
        "n",
        "k",
        "lo",
        "hi",
        "current",
        "pos",
        "i",
        "sum",
        "p",
        "point",
    )
    t, n, k, lo, hi, last, pos, i, total, p, m = b.args
    gap = b.sub(p, m)
    a = b.add(total, b.mul(gap, gap))
    j = b.add(i, 1)
    b.branch(
        b.ge(j, b.mul(k, D)),
        ("test", t, n, k, lo, hi, last, a),
        ("distance", t, n, k, lo, hi, last, pos, j, a),
    )
    b = Block(lines, "test", "t", "n", "k", "lo", "hi", "current", "energy")
    t, n, k, lo, hi, last, energy = b.args
    hit = eq(b, energy, 0)
    legal = b.instr("bool.or", hit, b.ge(energy, LOWER), typ="bool")
    price = b.sel(hit, hi, last)
    b.branch(legal, ("commit", t, n, k, lo, hi, price), ("reject",))
    b = Block(lines, "commit", "t", "n", "k", "lo", "hi", "price")
    t, n, k, lo, hi, price = b.args
    b.save(t, price)
    nxt = b.add(t, 1)
    b.branch(b.ge(nxt, n), ("done",), ("frame", nxt, n, k, lo, hi, price))
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    Path("keyprice.hepta").write_text(generate())
