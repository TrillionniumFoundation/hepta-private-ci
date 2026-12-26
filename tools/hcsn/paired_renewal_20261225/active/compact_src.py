"""Generate a native HIA batch decoder for pairs of unsigned 16-bit quote offsets."""

from pathlib import Path
from learned_src import entry, length, eq, conj, reject, complete
from native_src import Block

N = 1023
Q = 1 << 36
F = 21
ORIGIN = 274 << (F - 8)
SPAN = 6 << (F - 8)
INTERP = F - 14
SIN = 1 + (SPAN >> INTERP)
SIZE = SIN + 4 * N + 1
TOL = 492031


def price(b, address):
    def byte(pos):
        u = b.instr("buffer.load", b.x, b.cast(pos, "usize"), typ="u8")
        return b.cast(u, "i64")

    return b.add(byte(address), b.mul(256, byte(b.add(address, 1))))


def generate():
    lines = entry("quotepair")
    b = Block(lines, "e")
    z = length(b, b.x)
    n = b.shr(z, 2)
    correct = conj(
        b,
        b.ge(n, 1),
        b.ge(131072, n),
        eq(b, z, b.mul(n, 4)),
        eq(b, length(b, b.y), b.mul(n, 8)),
        eq(b, length(b, b.m), 8 * SIZE),
    )
    b.branch(correct, ("next", 0, n), ("reject",))
    reject(lines)
    b = Block(lines, "next", "i", "n")
    i, n = b.args
    k = b.mul(4, i)
    a = price(b, k)
    c = price(b, b.add(k, 2))
    b.branch(
        conj(b, b.ge(SPAN - 1, a), b.ge(SPAN - 1, c)),
        ("inverse", i, n, a, c),
        ("reject",),
    )
    b = Block(lines, "inverse", "i", "n", "a", "b")
    i, n, a, c = b.args
    p = b.table(0, a, INTERP)
    q = b.table(0, c, INTERP)
    # The sum of index values is rounded once. The half-difference orders that diagonal.
    value = b.add(b.mul(4 * N, b.add(p, q)), (16 * N // 3) * Q)
    t = b.rnd(value, 36)
    err = b.sub(value, b.mul(t, Q))
    ok = conj(
        b, b.ge(t, 0), b.ge(2 * N, t), b.ge(Q // 16, err), b.ge(err, b.sub(0, Q // 16))
    )
    lo = b.sel(b.ge(t, N), b.sub(t, N), 0)
    hi = b.sel(b.ge(t, N), N, t)
    b.branch(ok, ("bisect", i, n, t, b.sub(p, q), lo, hi), ("reject",))
    b = Block(lines, "bisect", "i", "n", "t", "d", "lo", "hi")
    i, n, t, d, lo, hi = b.args
    j = b.shr(b.add(lo, hi), 1)
    k = b.sub(t, j)
    a = b.add(2 * N // 3, b.mul(2, j))
    c = b.add(N // 3, k)

    def sample(k):
        return b.load(b.m, b.add(k, SIN))

    exact = b.sub(b.add(b.mul(2, sample(c)), b.mul(4, sample(b.add(a, c)))), sample(a))
    error = b.sub(b.mul(2, exact), d)
    accept = conj(b, b.ge(2 * TOL, error), b.ge(error, b.sub(0, 2 * TOL)))
    high = b.ge(error, 0)
    left = b.sel(high, b.add(j, 1), lo)
    right = b.sel(high, hi, b.sub(j, 1))
    b.branch(
        accept,
        ("save", i, n, b.add(b.mul(j, N + 1), k)),
        ("narrow", i, n, t, d, left, right),
    )
    b = Block(lines, "narrow", "i", "n", "t", "d", "lo", "hi")
    i, n, t, d, lo, hi = b.args
    b.branch(b.ge(hi, lo), ("bisect", *b.args), ("reject",))
    b = Block(lines, "save", "i", "n", "pair")
    i, n, pair = b.args
    b.save(i, pair)
    i1 = b.add(i, 1)
    b.branch(b.ge(i1, n), ("done",), ("next", i1, n))
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    Path("quotepair.hepta").write_text(generate())
