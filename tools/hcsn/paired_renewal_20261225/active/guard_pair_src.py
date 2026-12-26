"""HIA lower bound on the difference of two scores on the same feature box."""

from pathlib import Path
from native_src import Block
from learned_src import entry, length, eq, conj, reject, complete
from guard_src import MAX_ROWS, WIDTH, CLASSES, STRIDE, EXTRA, Q

WORDS = 2 + 4 * WIDTH


def render():
    lines = entry("fire_pair")
    b = Block(lines, "e")
    size = length(b, b.x)
    n = b.instr("int.div.checked", size, 8 * WORDS)
    ok = conj(
        b,
        b.ge(n, 1),
        b.ge(MAX_ROWS, n),
        eq(b, size, b.mul(n, 8 * WORDS)),
        eq(b, length(b, b.m), 8 * STRIDE * CLASSES),
        eq(b, length(b, b.y), b.mul(n, 8)),
    )
    b.branch(ok, ("read", 0, n), ("reject",))
    reject(lines)
    b = Block(lines, "read", "i", "n")
    i, n = b.args
    p = b.mul(i, WORDS)
    a = b.load(b.x, p)
    c = b.load(b.x, b.add(p, 1))
    valid = conj(b, b.ge(a, 0), b.ge(c, 0), b.ge(CLASSES - 1, a), b.ge(CLASSES - 1, c))
    b.branch(valid, ("init", i, n, b.add(p, 2), a, c), ("reject",))
    b = Block(lines, "init", "i", "n", "p", "a", "c")
    i, n, p, a, c = b.args
    t = b.mul(a, STRIDE)
    v = b.mul(c, STRIDE)
    s = b.sub(b.sub(b.load(b.m, t), b.load(b.m, v)), 2 * EXTRA)
    b.jump("loop", i, n, p, b.add(t, 1), b.add(v, 1), 0, s)
    b = Block(lines, "loop", "i", "n", "p", "t", "v", "j", "s")
    i, n, p, t, v, j, s = b.args
    q = b.add(p, b.mul(j, 2))
    low = b.load(b.x, q)
    high = b.load(b.x, b.add(q, 1))
    limit = b.sel(eq(b, b.instr("bit.and", j, 1), 0), Q, 2 * Q)
    ok = conj(b, b.ge(low, 0), b.ge(high, low), b.ge(limit, high))
    b.branch(ok, ("term", *b.args, low, high), ("reject",))
    b = Block(lines, "term", "i", "n", "p", "t", "v", "j", "s", "low", "high")
    i, n, p, t, v, j, s, low, high = b.args
    w = b.sub(b.load(b.m, b.add(t, j)), b.load(b.m, b.add(v, j)))
    s = b.add(s, b.mul(w, b.sel(b.ge(w, 0), low, high)))
    j1 = b.add(j, 1)
    b.branch(b.ge(j1, 2 * WIDTH), ("save", i, n, s), ("loop", i, n, p, t, v, j1, s))
    b = Block(lines, "save", "i", "n", "s")
    i, n, s = b.args
    b.save(i, s)
    k = b.add(i, 1)
    b.branch(b.ge(k, n), ("done",), ("read", k, n))
    return complete(lines, Block(lines, "done"))


if __name__ == "__main__":
    Path("fire_pair.hepta").write_text(render())
