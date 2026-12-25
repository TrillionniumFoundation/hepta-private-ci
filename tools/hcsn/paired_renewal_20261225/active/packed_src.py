"""Generate HIA for sparse scores from only seven boundary pairs per byte, or plain bytes."""

from pathlib import Path
from native_src import Block, Q
from learned_src import conj, length, eq, reject, complete, entry
from quotes import B0

COUNT = 5093
ITEMS = 29418
BIAS = 256
CODE = BIAS + 4 * 128
PTR = CODE + 4 * COUNT
LABEL = PTR + 4 * (COUNT + 1)
WORD = LABEL + ITEMS
SIZE = WORD + ITEMS
OUT = 128 * 64
QB = 1 << 40
B = round(QB * B0)


def word(b, pos):
    v = b.instr("buffer.load.u64.le", b.m, b.cast(pos, "usize"), typ="u64")
    return b.instr("bit.and", b.cast(v, "i64"), (1 << 32) - 1)


def byte(b, buf, pos):
    return b.cast(b.instr("buffer.load", buf, b.cast(pos, "usize"), typ="u8"), "i64")


def render(physical=True):
    kind = "priced" if physical else "discrete"
    lines = entry(kind)
    b = Block(lines, "e")
    tests = conj(
        b,
        eq(b, length(b, b.x), 64 * 14 * 8 if physical else 64),
        eq(b, length(b, b.m), SIZE),
        eq(b, length(b, b.y), OUT * 8),
    )
    b.branch(tests, ("frame", 0, 0), ("reject",))
    reject(lines)
    b = Block(lines, "frame", "t", "ctx")
    t, c = b.args
    if physical:
        b.jump("bits", t, c, 0, 0)
        b = Block(lines, "bits", "t", "ctx", "j", "xv")
        t, c, j, x = b.args
        addr = b.sum(b.mul(t, 14), b.sub(6, j))
        prev = b.sel(b.ge(t, 1), b.sub(addr, 14), addr)
        a = b.load(b.x, addr)
        d = b.load(b.x, b.add(addr, 7))
        old = b.sel(
            b.ge(t, 1), b.add(b.load(b.x, prev), b.load(b.x, b.add(prev, 7))), 2 * B
        )
        ok = conj(b, b.ge(a, QB), b.ge(d, QB), b.ge(2 * QB, a), b.ge(2 * QB, d))
        b.branch(ok, ("push", t, c, j, x, a, d, old), ("reject",))
        b = Block(lines, "push", "t", "ctx", "j", "xv", "a", "d", "old")
        t, c, j, x, a, d, old = b.args
        pos = b.ge(b.mul(2, b.add(a, d)), b.add(old, 2 * B))
        v = b.add(b.mul(2, x), b.sel(pos, 1, 0))
        b.branch(b.ge(j, 6), ("context", t, c, v), ("bits", t, c, b.add(j, 1), v))
    else:
        v = byte(b, b.x, t)
        b.branch(b.ge(127, v), ("context", t, c, v), ("reject",))
    b = Block(lines, "context", "t", "ctx", "ch")
    t, c, v = b.args
    code = b.instr("bit.and", b.add(b.mul(128, c), v), (1 << 28) - 1)
    b.jump("base", t, code, 0)
    b = Block(lines, "base", "t", "ctx", "j")
    t, c, j = b.args
    bias = word(b, b.add(BIAS, b.mul(4, j)))
    b.save(b.add(b.mul(t, 128), j), b.sub(0, bias))
    b.branch(b.ge(j, 127), ("probe", t, c, 1), ("base", t, c, b.add(j, 1)))
    b = Block(lines, "probe", "t", "ctx", "k")
    t, c, k = b.args
    mask = b.sub(b.instr("int.shl.checked", 1, b.mul(7, k)), 1)
    code = b.add(b.mul(1 << 28, k), b.instr("bit.and", c, mask))
    b.jump("find", t, c, k, code, 0, COUNT)
    b = Block(lines, "find", "t", "ctx", "k", "code", "low", "high")
    t, c, k, code, lo, hi = b.args
    mid = b.shr(b.add(lo, hi), 1)
    item = word(b, b.add(CODE, b.mul(4, mid)))
    left = b.ge(item, code)
    low = b.sel(left, lo, b.add(mid, 1))
    high = b.sel(left, mid, hi)
    b.branch(
        eq(b, item, code), ("found", t, c, k, mid), ("bisect", t, c, k, code, low, high)
    )
    b = Block(lines, "bisect", "t", "ctx", "k", "code", "low", "high")
    t, c, k, code, lo, hi = b.args
    b.branch(b.ge(lo, hi), ("advance", t, c, k), ("find", t, c, k, code, lo, hi))
    b = Block(lines, "found", "t", "ctx", "k", "mid")
    t, c, k, mid = b.args
    start = b.add(PTR, b.mul(4, mid))
    p, z = word(b, start), word(b, b.add(4, start))
    b.branch(
        conj(b, b.ge(z, b.add(p, 1)), b.ge(ITEMS, z)),
        ("entry", t, c, k, p, z),
        ("reject",),
    )
    b = Block(lines, "entry", "t", "ctx", "k", "p", "last")
    t, c, k, p, z = b.args
    label = byte(b, b.m, b.add(LABEL, p))
    val = byte(b, b.m, b.add(WORD, p))
    b.branch(b.ge(127, label), ("put", t, c, k, p, z, label, val), ("reject",))
    b = Block(lines, "put", "t", "ctx", "k", "p", "last", "label", "value")
    t, c, k, p, z, label, val = b.args
    idx = b.add(b.mul(128, t), label)
    b.save(idx, b.add(b.load(b.y, idx), b.mul(Q // 16, val)))
    nxt = b.add(p, 1)
    b.branch(b.ge(nxt, z), ("advance", t, c, k), ("entry", t, c, k, nxt, z))
    b = Block(lines, "advance", "t", "ctx", "k")
    t, c, k = b.args
    again = conj(b, b.ge(t, k), b.ge(3, k))
    b.branch(again, ("probe", t, c, b.add(k, 1)), ("done", t, c))
    b = Block(lines, "done", "t", "ctx")
    t, c = b.args
    b.branch(b.ge(t, 63), ("ok",), ("frame", b.add(t, 1), c))
    return complete(lines, Block(lines, "ok"))


if __name__ == "__main__":
    for f, mode in [("priced", True), ("discrete", False)]:
        Path(f + ".hepta").write_text(render(mode))
