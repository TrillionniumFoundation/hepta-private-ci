"""Generate scalar HIA for fitting an entire terminal-label marker and using it."""

from pathlib import Path
from native_src import Q, Block
from quote_src import Contract, MODEL, HARMONIC, BOUND, floorclip

TANH = MODEL
MEMORY = TANH + 12 * 2048 + 1
FIT = 49
D = 24


def entry(name):
    return [
        "hia-asm.v1 hepta.hia.program.v9 marker_" + name,
        "fn "
        + name
        + "(e_x:readbuf,e_m:readbuf,e_y:mutbuf) -> (u32) effects(read,write,trap) entry(e)",
    ]


def length(b, buf):
    return b.cast(b.instr("buffer.len", buf, typ="usize"), "i64")


def eq(b, v, w):
    return b.instr("compare.eq", v, w, typ="bool")


def conj(b, *checks):
    s = checks[0]
    for x in checks[1:]:
        s = b.instr("bool.and", s, x, typ="bool")
    return s


def reject(lines):
    b = Block(lines, "reject")
    lines.append("  ret(" + b.c(255, "u32") + ")")


def complete(lines, b):
    lines.append("  ret(" + b.c(0, "u32") + ")")
    lines.append("end")
    return "\n".join(lines) + "\n"


def learn():
    lines = entry("learn")
    b = Block(lines, "e")
    size = length(b, b.x)
    n = b.instr("int.div.checked", size, 12 * D * 8)
    tests = conj(
        b,
        b.ge(n, 1),
        b.ge(256, n),
        eq(b, size, b.mul(12 * D * 8, n)),
        eq(b, length(b, b.m), b.mul(13 * 8, n)),
        eq(b, length(b, b.y), FIT * 8),
    )
    b.branch(tests, ("sum", 0, 0, 0, 0, b.mul(n, 12)), ("reject",))
    reject(lines)
    b = Block(lines, "sum", "k", "slot", "acc", "norm", "end")
    k, j, acc, norm, end = b.args
    person = b.instr("int.div.checked", j, 12)
    d = b.load(b.m, b.add(j, person))
    y = b.load(b.m, b.add(b.mul(person, 13), 12))
    item = b.load(b.x, b.add(b.mul(j, D), k))
    lim = 1 << 17
    tests = conj(
        b,
        b.ge(lim, item),
        b.ge(item, b.sub(0, lim)),
        b.ge(1, d),
        b.ge(d, b.sub(0, 1)),
        b.ge(1, y),
        b.ge(y, b.sub(0, 1)),
        b.instr("compare.ne", d, 0, typ="bool"),
        b.instr("compare.ne", y, 0, typ="bool"),
    )
    b.branch(tests, ("accumulate", k, j, acc, norm, end, item, d, y), ("reject",))
    b = Block(lines, "accumulate", "k", "j", "a", "norm", "end", "item", "d", "label")
    k, j, a, norm, end, item, d, y = b.args
    add = b.add(a, b.mul(item, b.mul(d, y)))
    j1 = b.add(j, 1)
    b.branch(b.ge(j1, end), ("term", k, add, norm, end), ("sum", k, j1, add, norm, end))
    b = Block(lines, "term", "k", "a", "norm", "end")
    k, a, norm, end = b.args
    norm = b.add(norm, b.mul(a, a))
    b.save(b.add(k, D), a)
    k1 = b.add(k, 1)
    b.branch(b.ge(k1, D), ("root", norm, 0, 1 << 31), ("sum", k1, 0, 0, norm, end))
    b = Block(lines, "root", "sq", "low", "high")
    sq, lo, hi = b.args
    mid = b.shr(b.add(lo, hi), 1)
    lower = b.ge(sq, b.mul(mid, mid))
    newlo = b.sel(lower, mid, lo)
    newhi = b.sel(lower, hi, mid)
    b.branch(
        b.ge(b.add(newlo, 1), newhi), ("validate", newlo), ("root", sq, newlo, newhi)
    )
    b = Block(lines, "validate", "r")
    r = b.args[0]
    b.save(48, r)
    b.branch(b.ge(r, 1), ("normalize", 0, r), ("reject",))
    b = Block(lines, "normalize", "k", "r")
    k, r = b.args
    a = b.load(b.y, b.add(D, k))
    w = b.instr("int.div.checked", b.mul(a, Q), r)
    b.save(k, w)
    k1 = b.add(k, 1)
    b.branch(b.ge(k1, D), ("ok",), ("normalize", k1, r))
    return complete(lines, Block(lines, "ok"))


def smooth(b, x):
    a = floorclip(b, x, Q)
    aa = b.rnd(b.mul(a, a), 22)
    return floorclip(b, b.rnd(b.mul(aa, b.sub(3 * Q, b.mul(2, a))), 22), Q)


def recall():
    lines = entry("recall")
    b = Block(lines, "e")
    size = length(b, b.x)
    groups = b.instr("int.div.checked", size, 25 * 8)
    checks = conj(
        b,
        b.ge(groups, 1),
        b.ge(64, groups),
        eq(b, size, b.mul(25 * 8, groups)),
        eq(b, length(b, b.m), MEMORY * 8),
        eq(b, length(b, b.y), 16),
    )
    b.branch(checks, ("dot", groups, 0, 0, 0, 0, 0, 0), ("reject",))
    reject(lines)
    b = Block(lines, "dot", "n", "j", "i", "u", "p", "minus", "f")
    n, j, i, u, p, m, f = b.args
    x = b.load(b.x, b.add(b.mul(j, 25), i))
    w = b.load(b.m, i)
    z = b.add(u, b.mul(w, x))
    i1 = b.add(i, 1)
    b.branch(b.ge(i1, D), ("cue", n, j, z, p, m, f), ("dot", n, j, i1, z, p, m, f))
    b = Block(lines, "cue", "n", "j", "z", "p", "minus", "f")
    n, j, z, p, m, f = b.args
    c = smooth(b, b.add(b.rnd(z, 16), Q // 2))
    d = b.load(b.x, b.add(b.mul(j, 25), 24))
    ok = b.instr("bool.or", eq(b, d, 1), eq(b, d, b.sub(0, 1)), typ="bool")
    b.branch(ok, ("pulse", n, j, 0, p, m, f, c, d), ("reject",))
    b = Block(lines, "pulse", "n", "j", "t", "p", "minus", "f", "c", "d")
    n, j, t, p, m, f, c, d = b.args
    pressure = b.rnd(b.add(p, m), 1)
    same = smooth(b, b.mul(60, b.mul(pressure, d)))
    strength = b.mul(6, b.sub(Q, b.rnd(b.mul(c, b.sub(Q, same)), 22)))
    shift = b.rnd(b.mul(pressure, strength), 22)
    idx = floorclip(b, b.add(shift, 6 * Q), 12 * Q - 1)
    signal = b.table(TANH, idx, 11)
    v = Contract.speed_at(b, b.mul(d, round(0.09 * Q * Q)), signal)
    phi = b.instr("bit.and", b.add(f, v), Q - 1)
    ac = b.sub(b.table(HARMONIC, phi, 8), b.table(HARMONIC, f, 8))
    plus = b.sub(b.sum(b.rnd(p, 1), v, ac), Q // 2)
    minus = b.sub(b.add(b.rnd(m, 1), v), b.add(ac, Q // 2))
    t1 = b.add(t, 1)
    b.branch(
        b.ge(t1, 6),
        ("next", n, j, plus, minus, phi),
        ("pulse", n, j, t1, plus, minus, phi, c, d),
    )
    b = Block(lines, "next", "n", "j", "p", "minus", "f")
    n, j, p, m, f = b.args
    j1 = b.add(j, 1)
    b.branch(b.ge(j1, n), ("send", p, m), ("dot", n, j1, 0, 0, p, m, f))
    b = Block(lines, "send", "p", "minus")
    for i, y in enumerate(b.args):
        packet = b.table(BOUND, floorclip(b, b.add(y, Q), 2 * Q - 1), 10)
        b.save(i, packet)
    # The next block has no access to internal state. Recover both pressures
    # using only their monotone price table and the public packets.
    b.jump("inverse", 0, 0, 8192, 0)
    b = Block(lines, "inverse", "col", "lo", "hi", "sum")
    col, lo, hi, z = b.args
    val = b.load(b.y, col)
    mid = b.shr(b.add(lo, hi), 1)
    lower = b.ge(val, b.load(b.m, b.add(BOUND, mid)))
    l = b.sel(lower, mid, lo)
    h = b.sel(lower, hi, mid)
    b.branch(
        b.ge(b.add(l, 1), h), ("linear", col, l, h, z, val), ("inverse", col, l, h, z)
    )
    b = Block(lines, "linear", "col", "lo", "hi", "z", "v")
    col, lo, hi, z, v = b.args
    left = b.load(b.m, b.add(BOUND, lo))
    span = b.sub(b.load(b.m, b.add(BOUND, hi)), left)
    part = b.instr(
        "int.div.checked", b.add(b.mul(b.sub(v, left), 1024), b.shr(span, 1)), span
    )
    y = b.sub(b.sum(b.mul(lo, 1024), part), Q)
    total = b.add(z, y)
    b.branch(b.ge(col, 1), ("decide", total), ("inverse", 1, 0, 8192, total))
    b = Block(lines, "decide", "total")
    pred = b.sel(b.ge(b.args[0], 1), 1, 0)
    lines.append("  ret(" + b.cast(pred, "u32") + ")")
    lines.append("end")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    for f in (learn, recall):
        Path(f.__name__ + ".hepta").write_text(f())
