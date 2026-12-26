"""Emit a bounded signed Q24 recurrence using verified unsigned HIA operations."""

from pathlib import Path

from emitter import Function

MODULE = "cell_eligibility_q24"
Q = 1 << 24
B = 4 * Q
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LIMITS = [Q // 2, Q // 4, Q // 2, Q, Q, Q, Q] + [B] * 8


def dot(f, pairs):
    """Offset expansion, one downward rounding after the complete dot product."""
    positive = f.const(len(pairs) * B * B + B * Q)
    negative = f.const(0)
    for left, right in pairs:
        positive = f.calc("int.add.checked", positive,
                          f.calc("int.mul.checked", left, right))
        negative = f.calc("int.add.checked", negative,
                          f.calc("int.mul.checked", f.const(B),
                                 f.calc("int.add.checked", left, right)))
    return f.calc("int.shr.checked",
                  f.calc("int.sub.checked", positive, negative), f.const(24))


def render():
    f = Function("f0", BUFFERS, "u32")
    checks = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(size))
              for buf, size in zip(f.args, (128, 64, 0), strict=True)]
    f.branch(f.both(*checks), "b1", f.args, "b99", [])
    source, output, _ = f.block("b1", BUFFERS)
    words = [f.op("u64", f"buffer.load.u64.le({source},{f.cast(f.const(i * 8), 'usize')})")
             for i in range(16)]
    checks = [f.compare("eq", words[0], f.const(1))]
    for word, limit in zip(words[1:], LIMITS, strict=True):
        checks += [f.compare("ge", word, f.const(B - limit)),
                   f.compare("le", word, f.const(B + limit))]
    f.branch(f.both(*checks), "b2", [output] + words[1:], "b99", [])
    output, *values = f.block("b2", ["mutbuf"] + ["u64"] * 15)
    a, c, d, t0, t1, u0, u1, x0, x1, e00, e01, e10, e11, z0, z1 = values
    one = f.const(B + Q)
    results = [dot(f, terms) for terms in (
        ((a, x0), (t0, u0)),
        ((c, x0), (d, x1), (t1, u1)),
        ((a, e00), (one, u0)),
        ((a, e01),),
        ((c, e00), (d, e10)),
        ((c, e01), (d, e11), (one, u1)),
        ((a, z0), (one, u0)),
        ((d, z1), (one, u1)),
    )]
    valid = f.both(*(f.compare("le", value, f.const(2 * B)) for value in results))
    f.branch(valid, "b3", [output] + results, "b99", [])
    output, *results = f.block("b3", ["mutbuf"] + ["u64"] * 8)
    for index, value in enumerate(results):
        address = f.cast(f.const(index * 8), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{address},{value})")
    f.ret(f.cast(f.const(64), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + f.finish() + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
