"""Two HIA programs. One word on the wire, two previous rate indices held locally."""

from pathlib import Path
from native_src import Block
from learned_src import entry, length, eq, conj, reject, complete
from compact_src import price

N = 1023
B = 30
Q = 1 << B
FB = 15
GRID = 9
OFFSET = 3 * N + 1
SIZE = OFFSET + (1 << GRID) + 2
TOL = (1 << (B - FB - 1)) + 6


def quote(b, u, v, w):
    def node(i):
        return b.load(b.m, i)

    pair = b.add(u, v)
    z = b.sum(
        node(w),
        b.sub(node(b.add(v, w)), node(v)),
        b.sub(node(b.add(pair, w)), node(pair)),
    )
    i = b.sel(b.ge(z, Q), Q, z)
    return b.table(OFFSET, i, B - GRID)


def put(b, addr, value):
    for j, q in enumerate((value, b.shr(value, 8))):
        k = b.cast(b.add(addr, j), "usize")
        byte = b.cast(q, "u8")
        b.lines.append(f"  _ = buffer.store({b.y},{k},{byte})")


def program(decoder):
    name = "fire_read" if decoder else "fire_send"
    lines = entry(name)
    b = Block(lines, "e")
    size = length(b, b.x)
    n = b.shr(size, 1)
    good = conj(
        b,
        b.ge(size, 32),
        b.ge(1 << 20, size),
        eq(b, length(b, b.y), size),
        eq(b, length(b, b.m), SIZE * 8),
        eq(b, b.instr("bit.and", size, 31), 0),
    )
    b.branch(good, ("frame", 0, n, 0, 0), ("reject",))
    reject(lines)
    b = Block(lines, "frame", "i", "n", "u", "v")
    i, n, u, v = b.args
    w = price(b, b.mul(2, i))
    if decoder:
        b.jump("bisect", i, n, u, v, w, 0, N)
        b = Block(lines, "bisect", "i", "n", "u", "v", "word", "lo", "hi")
        i, n, u, v, word, lo, hi = b.args
        w = b.shr(b.add(lo, hi), 1)
        error = b.sub(quote(b, u, v, w), b.mul(word, 1 << (B - FB)))
        found = conj(b, b.ge(TOL, error), b.ge(error, -TOL))
        over = b.ge(error, 0)
        left = b.sel(over, lo, b.add(w, 1))
        right = b.sel(over, b.sub(w, 1), hi)
        b.branch(
            found, ("store", i, n, v, w, w), ("again", i, n, u, v, word, left, right)
        )
        b = Block(lines, "again", "i", "n", "u", "v", "word", "lo", "hi")
        b.branch(b.ge(b.args[-1], b.args[-2]), ("bisect", *b.args), ("reject",))
    else:
        b.branch(b.ge(N, w), ("lookup", i, n, u, v, w), ("reject",))
        b = Block(lines, "lookup", "i", "n", "u", "v", "w")
        i, n, u, v, w = b.args
        p = b.rnd(quote(b, u, v, w), B - FB)
        b.jump("store", i, n, v, w, p)
    b = Block(lines, "store", "i", "n", "v", "w", "send")
    i, n, v, w, result = b.args
    put(b, b.mul(2, i), result)
    j = b.add(i, 1)
    fresh = eq(b, b.instr("bit.and", j, 15), 0)
    b.branch(
        b.ge(j, n), ("done",), ("frame", j, n, b.sel(fresh, 0, v), b.sel(fresh, 0, w))
    )
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    for decoder, name in enumerate(("fire_send", "fire_read")):
        Path(name + ".hepta").write_text(program(bool(decoder)))
