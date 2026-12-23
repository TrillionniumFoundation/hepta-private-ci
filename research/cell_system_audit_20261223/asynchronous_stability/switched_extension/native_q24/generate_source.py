"""HIA source for two clipped shear cells; Python only emits program text."""

from pathlib import Path
from emitter import Function

MODULE = "cell_switch_q24"
Q = 1 << 24
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]


def render():
    f = Function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    checks = [
        f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(size))
        for buf, size in ((source, 24), (output, 16), (workspace, 0))
    ]
    f.branch(f.both(*checks), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    words = []
    for offset in (0, 8, 16):
        address = f.cast(f.const(offset), "usize")
        words.append(f.op("u64", f"buffer.load.u64.le({source},{address})"))
    operation, x, y = words
    valid = f.both(f.compare("ge", operation, f.const(1)),
                   f.compare("le", operation, f.const(2)),
                   f.compare("le", x, f.const(Q)), f.compare("le", y, f.const(Q)))
    f.branch(valid, "b2", [output, operation, x, y], "b99", [])
    output, operation, x, y = f.block("b2", ["mutbuf", "u64", "u64", "u64"])
    hx, hy = [f.calc("int.shr.checked", v, f.const(1)) for v in (x, y)]
    sx = f.calc("int.add.checked", hx, f.calc("int.mul.checked", y, f.const(2)))
    sy = f.calc("int.add.checked", hy, f.calc("int.mul.checked", x, f.const(2)))
    clipped = []
    for value in (sx, sy):
        condition, limit = f.compare("le", value, f.const(Q)), f.const(Q)
        clipped.append(f.op("u64", f"select({condition},{value},{limit})"))
    is_first = f.compare("eq", operation, f.const(1))
    values = [f.op("u64", f"select({is_first},{clipped[0]},{hx})"),
              f.op("u64", f"select({is_first},{hy},{clipped[1]})")]
    for offset, value in zip((0, 8), values):
        address = f.cast(f.const(offset), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{address},{value})")
    f.ret(f.cast(f.const(16), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + f.finish() + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
