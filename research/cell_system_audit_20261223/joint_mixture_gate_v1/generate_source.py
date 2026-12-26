"""Emit eight fixed dyadic wealth updates and one shared stopping decision."""

from pathlib import Path

from emitter import Function

MODULE = "cell_joint_mixture_q24"
Q = 1 << 24
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]


def render():
    f = Function("f0", BUFFERS, "u32")
    sizes = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(size))
             for buf, size in zip(f.args, (128, 96, 0), strict=True)]
    f.branch(f.both(*sizes), "b1", f.args, "b99", [])
    source, output, _ = f.block("b1", BUFFERS)
    words = [f.op("u64", f"buffer.load.u64.le({source},{f.cast(f.const(i * 8), 'usize')})")
             for i in range(16)]
    version, n, k, threshold, value, r0, r1, r2, *wealth = words
    checks = [f.compare("eq", version, f.const(1)), f.compare("lt", n, f.const(4096)),
              f.compare("ge", k, f.const(2)), f.compare("le", k, f.const(2048)),
              f.compare("le", threshold, f.const(2 * Q)), f.compare("le", value, f.const(2 * Q))]
    checks.extend(f.compare("eq", v, f.const(0)) for v in (r0, r1, r2))
    checks.extend(f.compare("le", w, f.const(8 * 2048 * Q)) for w in wealth)
    f.branch(f.both(*checks), "b2", [output, n, k, threshold, value, *wealth], "b99", [])
    output, n, k, threshold, value, *wealth = f.block("b2", ["mutbuf"] + ["u64"] * 12)
    cap = f.calc("int.mul.checked", k, f.const(8 * Q))
    total = wealth[0]
    for w in wealth[1:]:
        total = f.calc("int.add.checked", total, w)
    initial = f.both(*(f.compare("eq", w, f.const(Q)) for w in wealth))
    later = f.compare("gt", n, f.const(0))
    initial_ok = f.op("bool", f"bool.or({later},{initial})")
    checks = f.both(initial_ok, f.compare("lt", total, cap))
    f.branch(checks, "b3", [output, n, cap, threshold, value, *wealth], "b99", [])
    output, n, cap, threshold, value, *wealth = f.block("b3", ["mutbuf"] + ["u64"] * 12)
    after = []
    for shift, w in zip(range(2, 10), wealth, strict=True):
        offset = f.calc("int.sub.checked", f.calc("int.add.checked", value, f.const((1 << shift) * Q)), threshold)
        factor = f.calc("int.shr.checked", offset, f.const(shift))
        after.append(f.calc("int.shr.checked", f.calc("int.mul.checked", w, factor), f.const(24)))
    total = after[0]
    for w in after[1:]:
        total = f.calc("int.add.checked", total, w)
    count = f.calc("int.add.checked", n, f.const(1))
    f.branch(f.compare("ge", total, cap), "b4", [output, count, total, *after],
             "b5", [output, count, total, *after])
    for label, reached in (("b4", 1), ("b5", 0)):
        output, count, total, *after = f.block(label, ["mutbuf"] + ["u64"] * 10)
        f.jump("b6", [output, count, total, f.const(reached), *after])
    output, count, total, reached, *after = f.block("b6", ["mutbuf"] + ["u64"] * 11)
    for index, value in enumerate([f.const(1), count, total, reached, *after]):
        address = f.cast(f.const(index * 8), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{address},{value})")
    f.ret(f.cast(f.const(96), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + f.finish() + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
