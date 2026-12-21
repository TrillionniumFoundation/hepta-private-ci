"""Emit the bounded, driven 2D backward-Euler primitive in genuine HIA Core."""

import hashlib
from pathlib import Path

MODULE = "temporal_be_q24"
G_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"
S = 1 << 24
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LOOP = BUFFERS + ["u64", "u64", "u64"]


def signed(f, operation, *values):
    return f.op("i64", f"{operation}({','.join(values)})")


def constant(f, value):
    return f.cast(f.const(value), "i64")


def call_signed(f, name, *values):
    return f.op("i64", f'call({",".join(values)}) {{"function":"{name}"}}')


def row(f, source, workspace, index):
    position = f.calc("int.mul.checked", index, f.const(2))
    hx = call_signed(f, "f1", source, position)
    hy = call_signed(f, "f1", source, f.calc("int.add.checked", position, f.const(1)))
    offset = f.calc("int.add.checked", f.const(8), f.calc("int.mul.checked", index, f.const(4)))
    fields = []
    for j in range(4):
        raw = f.call("f2", workspace, f.calc("int.add.checked", offset, f.const(j)))
        fields.append(f.cast(raw if j == 0 else f.cast(raw, "i16"), "i64"))
    return hx, hy, *fields


def entry(function):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    size = f.cast(f.op("usize", f"buffer.len({workspace})"))
    f.branch(f.compare("ge", size, f.const(16)), "b1", f.args, "b99", f.args)
    source, output, workspace = f.block("b1", BUFFERS)
    ticks = f.call("f7", workspace, f.const(0))
    width = f.call("f7", workspace, f.const(1))
    valid = f.both(f.compare("le", ticks, f.const(512)),
                   f.compare("ge", width, f.const(1)), f.compare("le", width, f.const(512)))
    buffers = [source, output, workspace]
    f.branch(valid, "b2", buffers + [ticks, width], "b99", buffers)
    source, output, workspace, ticks, width = f.block("b2", BUFFERS + ["u64", "u64"])
    size = f.calc("int.mul.checked", width, f.const(8))
    conditions = []
    for buffer, expected in ((source, size), (output, size),
                             (workspace, f.calc("int.add.checked", size, f.const(16)))):
        actual = f.cast(f.op("usize", f"buffer.len({buffer})"))
        conditions.append(f.compare("eq", actual, expected))
    buffers = [source, output, workspace]
    f.branch(f.both(*conditions), "b3", buffers + [ticks, width, f.const(0)], "b99", buffers)
    source, output, workspace, ticks, width, index = f.block("b3", LOOP)
    args = [source, output, workspace, ticks, width]
    f.branch(f.compare("ge", index, width), "b5", args + [f.const(0)], "b4", args + [index])
    source, output, workspace, ticks, width, index = f.block("b4", LOOP)
    hx, hy, damping, rotation, ux, uy = row(f, source, workspace, index)
    valid = f.both(f.compare("ge", damping, constant(f, 64)),
                   f.compare("le", damping, constant(f, 512)),
                   *[f.compare("le", f.call("f3", value), f.const(bound))
                     for value, bound in ((hx, 8*S), (hy, 8*S), (rotation, 768), (ux, 4096), (uy, 4096))])
    args = [source, output, workspace, ticks, width, index]
    f.branch(valid, "b41", args + [hx, hy], "b99", args[:3])
    source, output, workspace, ticks, width, index, hx, hy = f.block("b41", LOOP + ["i64", "i64"])
    squared = signed(f, "int.add.checked", signed(f, "int.mul.checked", hx, hx),
                     signed(f, "int.mul.checked", hy, hy))
    valid = f.compare("le", squared, constant(f, (8*S)**2))
    next_index = f.calc("int.add.checked", index, f.const(1))
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [ticks, width, next_index], "b99", buffers)
    source, output, workspace, ticks, width, index = f.block("b5", LOOP)
    args = [source, output, workspace, ticks, width, index]
    f.branch(f.compare("ge", index, width), "b9", [output], "b6", args)
    source, output, workspace, ticks, width, index = f.block("b6", LOOP)
    hx, hy, damping, rotation, ux, uy = row(f, source, workspace, index)
    time = f.cast(ticks, "i64")
    drive_scale = signed(f, "int.mul.checked", time, constant(f, 16))
    rx = signed(f, "int.add.checked", hx, signed(f, "int.mul.checked", drive_scale, ux))
    ry = signed(f, "int.add.checked", hy, signed(f, "int.mul.checked", drive_scale, uy))
    xnew = f.call("f5", rx, ry, damping, rotation, time)
    negative_rotation = signed(f, "int.sub.checked", constant(f, 0), rotation)
    ynew = f.call("f5", ry, rx, damping, negative_rotation, time)
    position = f.calc("int.mul.checked", index, f.const(2))
    f.call("f6", output, position, xnew)
    f.call("f6", output, f.calc("int.add.checked", position, f.const(1)), ynew)
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, ticks, width, next_index])
    (output,) = f.block("b9", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    f.block("b99", BUFFERS)
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def read_long(function):
    f = function("f1", ["readbuf", "u64"], "i64")
    buffer, index = f.args
    offset, raw = f.calc("int.mul.checked", index, f.const(4)), f.const(0)
    for byte in range(4):
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        part = f.cast(f.op("u8", f"buffer.load({buffer},{address})"))
        raw = f.calc("int.add.checked", raw, f.calc("int.mul.checked", part, f.const(1 << (8*byte))))
    f.ret(f.cast(f.cast(raw, "i32"), "i64"))
    return f.finish()


def absolute(function):
    f = function("f3", ["i64"], "u64")
    (value,) = f.args
    zero = constant(f, 0)
    negative = f.compare("lt", value, zero)
    magnitude = signed(f, "int.sub.checked", zero, value)
    f.ret(f.cast(f.op("i64", f"select({negative},{magnitude},{value})")))
    return f.finish()


def update(function):
    f = function("f5", ["i64"] * 5, "u64")
    rx, ry, damping, rotation, ticks = f.args
    scale = constant(f, 65536)
    a = signed(f, "int.add.checked", scale, signed(f, "int.mul.checked", damping, ticks))
    b = signed(f, "int.mul.checked", rotation, ticks)
    denominator = signed(f, "int.add.checked", signed(f, "int.mul.checked", a, a),
                         signed(f, "int.mul.checked", b, b))
    numerator = signed(f, "int.mul.checked", scale,
                       signed(f, "int.sub.checked", signed(f, "int.mul.checked", a, rx),
                              signed(f, "int.mul.checked", b, ry)))
    half = signed(f, "int.div.checked", denominator, constant(f, 2))
    shifted = signed(f, "int.add.checked", numerator, half)
    quotient = signed(f, "int.div.checked", shifted, denominator)
    remainder = signed(f, "int.rem.checked", shifted, denominator)
    negative = f.compare("lt", remainder, constant(f, 0))
    previous = signed(f, "int.sub.checked", quotient, constant(f, 1))
    rounded = f.op("i64", f"select({negative},{previous},{quotient})")
    f.ret(f.cast(rounded))
    return f.finish()


def store_long(function):
    f = function("f6", ["mutbuf", "u64", "u64"], "u64")
    buffer, index, raw = f.args
    offset = f.calc("int.mul.checked", index, f.const(4))
    for byte in range(4):
        shifted = f.calc("int.shr.checked", raw, f.const(8*byte))
        value = f.cast(f.calc("bit.and", shifted, f.const(255)), "u8")
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        f.lines.append(f"  _ = buffer.store({buffer},{address},{value})")
    f.ret(raw)
    return f.finish()


def emitter_path():
    return Path(__file__).resolve().parents[2] / "seven_cell_audit_20261219/hia_diagonal_state/generate_source.py"


def render():
    dependency = emitter_path()
    raw = dependency.read_bytes()
    if hashlib.sha256(raw).hexdigest() != G_SHA:
        raise ValueError("pinned HIA source emitter changed")
    namespace = {"__name__": "pinned_emitter", "__file__": str(dependency)}
    exec(compile(raw, str(dependency), "exec"), namespace)
    function = namespace["Function"]
    functions = [entry(function), read_long(function), namespace["read_short"]("f2", "mutbuf"),
                 absolute(function), update(function), store_long(function), namespace["read_word"]()]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


if __name__ == "__main__":
    print(render(), end="")
