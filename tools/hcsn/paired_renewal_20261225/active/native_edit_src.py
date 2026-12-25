"""HIA trainer for an exact 16385-byte support set. No input-dependent host constants."""

from pathlib import Path
from native_src import Block
from learned_src import length, conj, eq, reject, entry, complete
from packed_src import byte

N = 16384
DEN = 2 * N + 128
H = 32768
P = 128
BIG = 256
TRI = BIG + N
BIAS = TRI + H
W1 = BIAS + 128
W2 = W1 + N
END = W2 + H
OFFSET = N + 1
M = OFFSET + 128
FRAC = 1 << 28


def read(b, base, pos):
    return b.load(b.y, b.add(base, pos))


def inc(b, base, pos):
    loc = b.add(base, pos)
    b.save(loc, b.add(1, b.load(b.y, loc)))


def write_program():
    lines = entry("adapt")
    b = Block(lines, "e")
    good = conj(
        b,
        eq(b, length(b, b.x), N + 1),
        eq(b, length(b, b.y), END * 8),
        eq(b, length(b, b.m), M * 8),
    )
    b.branch(good, ("clear",), ("reject",))
    reject(lines)
    b = Block(lines, "clear")
    lines.append(f"  _ = buffer.fill({b.y},{b.c(0, 'u8')})")
    x = byte(b, b.x, b.c(0))
    b.branch(b.ge(127, x), ("token", 1, 0, x), ("reject",))
    b = Block(lines, "token", "t", "a", "d")
    t, a, d = b.args
    x = byte(b, b.x, t)
    b.branch(b.ge(127, x), ("count", t, a, d, x), ("reject",))
    b = Block(lines, "count", "t", "a", "d", "xv")
    t, a, d, x = b.args
    pair = b.add(b.mul(d, 128), x)
    inc(b, 0, x)
    inc(b, P, d)
    inc(b, BIG, pair)
    key = b.sum(b.mul(N, a), pair, 1)
    index = b.instr("bit.and", b.shr(b.mul(key, 2654435761), 17), H - 1)
    b.branch(b.ge(t, 2), ("put", t, d, x, key, index), ("next", t, d, x))
    b = Block(lines, "put", "t", "d", "xv", "key", "index")
    t, d, x, key, j = b.args
    packed = read(b, TRI, j)
    tag = b.shr(packed, 16)
    ok = b.instr("bool.or", eq(b, tag, key), eq(b, tag, 0), typ="bool")
    nxt = b.instr("bit.and", b.add(j, 1), H - 1)
    b.branch(ok, ("insert", t, d, x, key, j, packed), ("put", t, d, x, key, nxt))
    b = Block(lines, "insert", "t", "d", "xv", "key", "index", "old")
    t, d, x, key, j, old = b.args
    count = b.instr("bit.and", old, 65535)
    b.save(b.add(TRI, j), b.sum(b.mul(key, 65536), count, 1))
    b.jump("next", t, d, x)
    b = Block(lines, "next", "t", "d", "xv")
    t, d, x = b.args
    b.branch(b.ge(t, N), ("base", 0), ("token", b.add(t, 1), d, x))
    b = Block(lines, "base", "k")
    k = b.args[0]
    b.save(b.add(BIAS, k), b.load(b.m, b.load(b.y, k)))
    b.branch(b.ge(k, 127), ("visit", 0), ("base", b.add(k, 1)))
    b = Block(lines, "visit", "i")
    i = b.args[0]
    val = read(b, BIG, i)
    b.branch(b.ge(val, 1), ("row", i, val), ("advance", i))
    b = Block(lines, "row", "i", "record")
    i, v = b.args
    second = b.ge(i, N)
    position = b.sel(second, b.sub(b.shr(v, 16), 1), i)
    child = b.instr("bit.and", position, N - 1)
    j = b.instr("bit.and", child, 127)
    k = b.shr(child, 7)
    n = b.instr("bit.and", v, 65535)
    prior = b.mul(8, b.add(b.mul(2, b.load(b.y, j)), 1))
    den = b.sel(second, b.mul(8, b.add(b.mul(DEN, read(b, BIG, child)), prior)), prior)
    mul = b.sel(second, b.add(read(b, P, k), 8), 1)
    num = b.mul(b.mul(DEN, n), mul)
    whole = b.instr("int.div.checked", num, den)
    rem = b.sub(num, b.mul(whole, den))
    frac = b.instr("int.div.checked", b.mul(rem, FRAC), den)
    ratio = b.add(b.mul(whole, FRAC), frac)
    b.jump("compare", i, ratio, 0, 128)
    b = Block(lines, "compare", "i", "r", "l", "h")
    i, r, l, h = b.args
    mid = b.shr(b.add(l, h), 1)
    threshold = b.load(b.m, b.add(OFFSET, mid))
    # A coincident quantization bucket is unresolved. It is never rounded blindly.
    b.branch(eq(b, threshold, r), ("tie",), ("cut", i, r, l, h, mid, threshold))
    b = Block(lines, "tie")
    lines.append("  ret(" + b.c(254, "u32") + ")")
    b = Block(lines, "cut", "i", "r", "lo", "hi", "mid", "threshold")
    i, r, l, h, mid, threshold = b.args
    higher = b.ge(r, threshold)
    lo = b.sel(higher, b.add(mid, 1), l)
    hi = b.sel(higher, h, mid)
    b.branch(b.ge(lo, hi), ("store", i, lo), ("compare", i, r, lo, hi))
    b = Block(lines, "store", "i", "v")
    i, v = b.args
    b.save(b.add(W1, i), v)
    b.jump("advance", i)
    b = Block(lines, "advance", "i")
    nxt = b.add(b.args[0], 1)
    b.branch(b.ge(nxt, N + H), ("ok",), ("visit", nxt))
    return complete(lines, Block(lines, "ok"))


if __name__ == "__main__":
    Path("adapt.hepta").write_text(write_program())
