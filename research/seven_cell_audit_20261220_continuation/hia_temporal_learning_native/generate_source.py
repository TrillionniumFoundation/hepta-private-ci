"""Emit a bounded Q24/Q16 backward-Euler VJP in real, pinned HIA Core."""

import hashlib
from pathlib import Path

MODULE = "temporal_be_vjp_q16"
G_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"
F_SHA = "c4ecd23309d2fc03d1f6124be5fb54033b1b02713c3f26a798faa877bb353ad5"
S, Q = 1 << 24, 1 << 16
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LOOP = BUFFERS + ["u64"] * 3


def signed(f, operation, *values):
    return f.op("i64", f"{operation}({','.join(values)})")


def constant(f, value):
    return f.cast(f.const(value), "i64")


def call_signed(f, name, *values):
    return f.op("i64", f'call({",".join(values)}) {{"function":"{name}"}}')


def row(f, source, workspace, index):
    offset = f.calc("int.mul.checked", index, f.const(4))
    values = [call_signed(f, "f1", source, f.calc("int.add.checked", offset, f.const(j)))
              for j in range(4)]
    offset = f.calc("int.add.checked", f.const(8), f.calc("int.mul.checked", index, f.const(2)))
    damping = f.cast(f.call("f2", workspace, offset), "i64")
    rotation = f.cast(f.cast(f.call("f2", workspace,
                      f.calc("int.add.checked", offset, f.const(1))), "i16"), "i64")
    return *values, damping, rotation


def entry(function):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    size = f.cast(f.op("usize", f"buffer.len({workspace})"))
    f.branch(f.compare("ge", size, f.const(16)), "b1", f.args, "b99", f.args)
    source, output, workspace = f.block("b1", BUFFERS)
    ticks, width = (f.call("f7", workspace, f.const(j)) for j in range(2))
    valid = f.both(f.compare("le", ticks, f.const(512)),
                   f.compare("ge", width, f.const(1)), f.compare("le", width, f.const(512)))
    buffers = [source, output, workspace]
    f.branch(valid, "b2", buffers + [ticks, width], "b99", buffers)
    source, output, workspace, ticks, width = f.block("b2", BUFFERS + ["u64"] * 2)
    sizes = [f.calc("int.mul.checked", width, f.const(n)) for n in (16, 24, 4)]
    sizes[2] = f.calc("int.add.checked", sizes[2], f.const(16))
    valid = f.both(*[f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), size)
                     for buf, size in zip((source, output, workspace), sizes, strict=True)])
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [ticks, width, f.const(0)], "b99", buffers)
    source, output, workspace, ticks, width, index = f.block("b3", LOOP)
    args = [source, output, workspace, ticks, width]
    f.branch(f.compare("ge", index, width), "b5", args + [f.const(0)], "b4", args + [index])
    source, output, workspace, ticks, width, index = f.block("b4", LOOP)
    zx, zy, ax, ay, damping, rotation = row(f, source, workspace, index)
    valid = f.both(f.compare("ge", damping, constant(f, 64)),
                   f.compare("le", damping, constant(f, 512)),
                   *[f.compare("le", f.call("f3", value), f.const(bound))
                     for value, bound in ((zx, 8*S), (zy, 8*S), (ax, 8*Q), (ay, 8*Q), (rotation, 768))])
    args = [source, output, workspace, ticks, width, index]
    f.branch(valid, "b41", args + [zx, zy, ax, ay], "b99", args[:3])
    source, output, workspace, ticks, width, index, zx, zy, ax, ay = f.block("b41", LOOP + ["i64"] * 4)
    conditions = []
    for x, y, scale in ((zx, zy, S), (ax, ay, Q)):
        squared = signed(f, "int.add.checked", signed(f, "int.mul.checked", x, x),
                         signed(f, "int.mul.checked", y, y))
        conditions.append(f.compare("le", squared, constant(f, (8*scale)**2)))
    buffers = [source, output, workspace]
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.branch(f.both(*conditions), "b3", buffers + [ticks, width, next_index], "b99", buffers)
    source, output, workspace, ticks, width, index = f.block("b5", LOOP)
    args = [source, output, workspace, ticks, width, index]
    f.branch(f.compare("ge", index, width), "b9", [output], "b6", args)
    source, output, workspace, ticks, width, index = f.block("b6", LOOP)
    zx, zy, ax, ay, damping, rotation = row(f, source, workspace, index)
    ticks = f.cast(ticks, "i64")
    mul = lambda x, y: signed(f, "int.mul.checked", x, y)
    add = lambda x, y: signed(f, "int.add.checked", x, y)
    sub = lambda x, y: signed(f, "int.sub.checked", x, y)
    rounded = lambda n, d: call_signed(f, "f5", n, d)
    scale = constant(f, 65536)
    a, b = add(scale, mul(damping, ticks)), mul(rotation, ticks)
    denominator = add(mul(a, a), mul(b, b))
    bx = rounded(mul(scale, add(mul(a, ax), mul(b, ay))), denominator)
    by = rounded(mul(scale, sub(mul(a, ay), mul(b, ax))), denominator)
    denominator = constant(f, 256*S)
    gl = rounded(sub(constant(f, 0), mul(ticks, add(mul(bx, zx), mul(by, zy)))), denominator)
    go = rounded(mul(ticks, sub(mul(by, zx), mul(bx, zy))), denominator)
    gvx, gvy = (rounded(mul(ticks, value), constant(f, 256)) for value in (bx, by))
    position = f.calc("int.mul.checked", index, f.const(6))
    for j, value in enumerate((bx, by, gl, go, gvx, gvy)):
        f.call("f6", output, f.calc("int.add.checked", position, f.const(j)), f.cast(value))
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, f.cast(ticks), width, next_index])
    (output,) = f.block("b9", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    f.block("b99", BUFFERS)
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def round_ratio(function):
    f = function("f5", ["i64", "i64"], "i64")
    numerator, denominator = f.args
    half = signed(f, "int.div.checked", denominator, constant(f, 2))
    shifted = signed(f, "int.add.checked", numerator, half)
    quotient = signed(f, "int.div.checked", shifted, denominator)
    remainder = signed(f, "int.rem.checked", shifted, denominator)
    negative = f.compare("lt", remainder, constant(f, 0))
    previous = signed(f, "int.sub.checked", quotient, constant(f, 1))
    f.ret(f.op("i64", f"select({negative},{previous},{quotient})"))
    return f.finish()


def emitter_path():
    return Path(__file__).resolve().parents[2] / "seven_cell_audit_20261219/hia_diagonal_state/generate_source.py"


def forward_emitter_path():
    return Path(__file__).resolve().parent.parent / "hia_temporal/generate_source.py"


def pinned(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("pinned HIA emitter changed")
    namespace = {"__name__": "pinned_emitter", "__file__": str(path)}
    exec(compile(raw, str(path), "exec"), namespace)
    return namespace


def render():
    generic, forward = pinned(emitter_path(), G_SHA), pinned(forward_emitter_path(), F_SHA)
    function = generic["Function"]
    functions = [entry(function), forward["read_long"](function), generic["read_short"]("f2", "mutbuf"),
                 forward["absolute"](function), round_ratio(function), forward["store_long"](function),
                 generic["read_word"]()]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


if __name__ == "__main__":
    print(render(), end="")
