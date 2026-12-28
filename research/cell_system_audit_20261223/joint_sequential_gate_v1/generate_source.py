"""Emit a bounded Q24 stopped test-wealth update; no data is evaluated here."""

from pathlib import Path

from emitter import Function

MODULE = "cell_joint_sequential_q24"
Q = 1 << 24
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]


def render():
    f = Function("f0", BUFFERS, "u32")
    sizes = [
        f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(size))
        for buf, size in zip(f.args, (64, 32, 0), strict=True)
    ]
    f.branch(f.both(*sizes), "b1", f.args, "b99", [])
    source, output, _ = f.block("b1", BUFFERS)
    words = [
        f.op("u64", f"buffer.load.u64.le({source},{f.cast(f.const(i * 8), 'usize')})")
        for i in range(8)
    ]
    version, n, wealth, k, threshold, observation, reserved0, reserved1 = words
    checks = [
        f.compare("eq", version, f.const(1)),
        f.compare("lt", n, f.const(4096)),
        f.compare("le", wealth, f.const(4096 * Q)),
        f.compare("ge", k, f.const(2)),
        f.compare("le", k, f.const(4096)),
        f.compare("le", threshold, f.const(2 * Q)),
        f.compare("le", observation, f.const(2 * Q)),
        f.compare("eq", reserved0, f.const(0)),
        f.compare("eq", reserved1, f.const(0)),
    ]
    f.branch(f.both(*checks), "b2", [output, n, wealth, k, threshold, observation], "b99", [])
    output, n, wealth, k, threshold, observation = f.block("b2", ["mutbuf"] + ["u64"] * 5)
    cap = f.calc("int.mul.checked", k, f.const(Q))
    later = f.compare("gt", n, f.const(0))
    initial = f.compare("eq", wealth, f.const(Q))
    initial_ok = f.op("bool", f"bool.or({later},{initial})")
    checks = f.both(initial_ok, f.compare("lt", wealth, cap))
    f.branch(checks, "b3", [output, n, wealth, cap, threshold, observation], "b99", [])
    output, n, wealth, cap, threshold, observation = f.block("b3", ["mutbuf"] + ["u64"] * 5)
    # Shift only a nonnegative offset sum; this implements floor for negative y-m.
    factor = f.calc("int.shr.checked", f.calc("int.sub.checked",
                    f.calc("int.add.checked", observation, f.const(4 * Q)), threshold), f.const(2))
    raw = f.calc("int.shr.checked", f.calc("int.mul.checked", wealth, factor), f.const(24))
    count = f.calc("int.add.checked", n, f.const(1))
    f.branch(f.compare("ge", raw, cap), "b4", [output, count, cap], "b5", [output, count, raw])
    output, count, cap = f.block("b4", ["mutbuf", "u64", "u64"])
    f.jump("b6", [output, count, cap, f.const(1)])
    output, count, raw = f.block("b5", ["mutbuf", "u64", "u64"])
    f.jump("b6", [output, count, raw, f.const(0)])
    output, count, wealth, reached = f.block("b6", ["mutbuf", "u64", "u64", "u64"])
    for index, value in enumerate([f.const(1), count, wealth, reached]):
        address = f.cast(f.const(index * 8), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{address},{value})")
    f.ret(f.cast(f.const(32), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + f.finish() + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
