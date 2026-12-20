"""Generate a native projected diagonal LMS update, using the pinned HIA emitter."""

import hashlib
from pathlib import Path

G_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"
MODULE = "local_lms_q24_update"
Q, S = 4096, 16777216
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LOOP = BUFFERS + ["u64", "u64", "u64"]


def row(f, source, workspace, width, index):
    first = f.calc("int.add.checked", f.const(8), index)
    second = f.calc("int.add.checked", first, width)
    return f.call("f1", source, index), f.call("f2", workspace, first), f.call("f2", workspace, second)


def entry(function):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    length = f.cast(f.op("usize", f"buffer.len({workspace})"))
    f.branch(f.compare("ge", length, f.const(16)), "b1", f.args, "b99", f.args)
    source, output, workspace = f.block("b1", BUFFERS)
    shift = f.call("f7", workspace, f.const(0))
    width = f.call("f7", workspace, f.const(1))
    valid = f.both(f.compare("le", shift, f.const(12)),
                   f.compare("ge", width, f.const(1)), f.compare("le", width, f.const(1024)))
    buffers = [source, output, workspace]
    f.branch(valid, "b2", buffers + [shift, width], "b99", buffers)
    source, output, workspace, shift, width = f.block("b2", BUFFERS + ["u64", "u64"])
    size = f.calc("int.mul.checked", width, f.const(4))
    conditions = []
    for buffer, expected in ((source, size), (output, size),
                             (workspace, f.calc("int.add.checked", size, f.const(16)))):
        actual = f.cast(f.op("usize", f"buffer.len({buffer})"))
        conditions.append(f.compare("eq", actual, expected))
    buffers = [source, output, workspace]
    f.branch(f.both(*conditions), "b3", buffers + [shift, width, f.const(0)], "b99", buffers)
    source, output, workspace, shift, width, index = f.block("b3", LOOP)
    args = [source, output, workspace, shift, width]
    f.branch(f.compare("ge", index, width), "b5", args + [f.const(0)], "b4", args + [index])
    source, output, workspace, shift, width, index = f.block("b4", LOOP)
    weight, inputs, target = row(f, source, workspace, width, index)
    valid = f.both(f.compare("le", f.call("f4", weight), f.const(S)),
                   f.compare("le", f.call("f3", inputs), f.const(Q)),
                   f.compare("le", f.call("f3", target), f.const(Q)))
    next_index = f.calc("int.add.checked", index, f.const(1))
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [shift, width, next_index], "b99", buffers)
    source, output, workspace, shift, width, index = f.block("b5", LOOP)
    args = [source, output, workspace, shift, width, index]
    f.branch(f.compare("ge", index, width), "b9", [output], "b6", args)
    source, output, workspace, shift, width, index = f.block("b6", LOOP)
    weight, inputs, target = row(f, source, workspace, width, index)
    updated = f.call("f5", weight, inputs, target, shift)
    f.call("f6", output, index, updated)
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, shift, width, next_index])
    (output,) = f.block("b9", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    f.block("b99", BUFFERS)
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def read_long(function):
    f = function("f1", ["readbuf", "u64"], "u64")
    buffer, index = f.args
    offset, value = f.calc("int.mul.checked", index, f.const(4)), f.const(0)
    for byte in range(4):
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        part = f.cast(f.op("u8", f"buffer.load({buffer},{address})"))
        value = f.calc("int.add.checked", value, f.calc("int.mul.checked", part, f.const(1 << (8 * byte))))
    f.ret(value)
    return f.finish()


def absolute_long(function):
    f = function("f4", ["u64"], "u64")
    (raw,) = f.args
    negative = f.compare("ge", raw, f.const(1 << 31))
    magnitude = f.calc("int.sub.checked", f.const(1 << 32), raw)
    f.ret(f.op("u64", f"select({negative},{magnitude},{raw})"))
    return f.finish()


def update(function):
    f = function("f5", ["u64"] * 4, "u64")
    weight, inputs, target, learning_shift = f.args
    bits = f.calc("int.add.checked", f.const(24), learning_shift)
    denominator = f.calc("int.shl.checked", f.const(1), bits)
    x, y = f.call("f3", inputs), f.call("f3", target)
    factor = f.calc("int.sub.checked", denominator, f.calc("int.mul.checked", x, x))
    first = f.calc("int.mul.checked", f.call("f4", weight), factor)
    offset = f.const(1 << 62)
    negative = f.compare("ge", weight, f.const(1 << 31))
    lower, upper = f.calc("int.sub.checked", offset, first), f.calc("int.add.checked", offset, first)
    total = f.op("u64", f"select({negative},{lower},{upper})")
    second = f.calc("int.mul.checked", f.const(S), f.calc("int.mul.checked", x, y))
    sign = f.const(1 << 15)
    left = f.both(f.compare("ge", inputs, sign), f.compare("lt", target, sign))
    right = f.both(f.compare("lt", inputs, sign), f.compare("ge", target, sign))
    negative = f.op("bool", f"bool.or({left},{right})")
    lower, upper = f.calc("int.sub.checked", total, second), f.calc("int.add.checked", total, second)
    total = f.op("u64", f"select({negative},{lower},{upper})")
    half = f.calc("int.shr.checked", denominator, f.const(1))
    rounded = f.calc("int.shr.checked", f.calc("int.add.checked", total, half), bits)
    center = f.calc("int.shr.checked", offset, bits)
    lower, upper = f.calc("int.sub.checked", center, f.const(S)), f.calc("int.add.checked", center, f.const(S))
    below = f.compare("lt", rounded, lower)
    clipped = f.op("u64", f"select({below},{lower},{rounded})")
    above = f.compare("gt", clipped, upper)
    clipped = f.op("u64", f"select({above},{upper},{clipped})")
    encoded = f.calc("int.add.checked", f.calc("int.sub.checked", clipped, lower), f.const((1 << 32) - S))
    f.ret(f.calc("bit.and", encoded, f.const((1 << 32) - 1)))
    return f.finish()


def store_long(function):
    f = function("f6", ["mutbuf", "u64", "u64"], "u64")
    buffer, index, raw = f.args
    offset = f.calc("int.mul.checked", index, f.const(4))
    for byte in range(4):
        shifted = f.calc("int.shr.checked", raw, f.const(8 * byte))
        value = f.cast(f.calc("bit.and", shifted, f.const(255)), "u8")
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        f.lines.append(f"  _ = buffer.store({buffer},{address},{value})")
    f.ret(raw)
    return f.finish()


def render():
    dependency = Path(__file__).parents[1] / "hia_diagonal_state/generate_source.py"
    raw = dependency.read_bytes()
    if hashlib.sha256(raw).hexdigest() != G_SHA:
        raise ValueError("pinned HIA source emitter changed")
    namespace = {"__name__": "pinned_emitter", "__file__": str(dependency)}
    exec(compile(raw, str(dependency), "exec"), namespace)
    function = namespace["Function"]
    functions = [entry(function), read_long(function), namespace["read_short"]("f2", "mutbuf"),
                 namespace["absolute"](), absolute_long(function), update(function),
                 store_long(function), namespace["read_word"]()]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


if __name__ == "__main__":
    print(render(), end="")
