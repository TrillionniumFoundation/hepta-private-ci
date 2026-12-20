"""Emit the Q24-state candidate using the frozen G source emitter helpers."""

import argparse
import hashlib
from pathlib import Path


G_GENERATOR_SHA = "1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189"
MODULE = "temporal_diag_q24_state_step"
Q = 4096
S = Q * Q
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LOOP = BUFFERS + ["u64", "u64", "u64"]


def dependency(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != G_GENERATOR_SHA:
        raise ValueError("original G generator identity")
    namespace = {"__name__": "frozen_g_emitter", "__file__": str(path)}
    exec(compile(raw, str(path), "exec"), namespace)
    return namespace


def load_row(f, source, workspace, width, index):
    second = f.calc("int.add.checked", width, index)
    state = f.calc("int.add.checked", f.const(4), index)
    inputs = f.calc("int.add.checked", f.const(4), second)
    return (
        f.call("f1", source, index),
        f.call("f1", source, second),
        f.call("f2", workspace, state),
        f.call("f2", workspace, inputs),
    )


def entry(function):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    length = f.cast(f.op("usize", f"buffer.len({workspace})"))
    f.branch(f.compare("ge", length, f.const(16)), "b1", f.args, "b99", f.args)
    source, output, workspace = f.block("b1", BUFFERS)
    mode = f.call("f8", workspace, f.const(0))
    width = f.call("f8", workspace, f.const(1))
    valid = f.both(
        f.compare("le", mode, f.const(1)),
        f.compare("ge", width, f.const(1)),
        f.compare("le", width, f.const(1024)),
    )
    buffers = [source, output, workspace]
    f.branch(valid, "b2", buffers + [mode, width], "b99", buffers)
    source, output, workspace, mode, width = f.block("b2", BUFFERS + ["u64", "u64"])
    source_size = f.calc("int.mul.checked", width, f.const(4))
    output_size = f.calc("int.mul.checked", width, f.const(4))
    workspace_size = f.calc(
        "int.add.checked", f.calc("int.mul.checked", width, f.const(8)), f.const(16)
    )
    conditions = []
    for buf, size in (
        (source, source_size),
        (output, output_size),
        (workspace, workspace_size),
    ):
        actual = f.cast(f.op("usize", f"buffer.len({buf})"))
        conditions.append(f.compare("eq", actual, size))
    buffers = [source, output, workspace]
    f.branch(
        f.both(*conditions), "b3", buffers + [mode, width, f.const(0)], "b99", buffers
    )
    source, output, workspace, mode, width, index = f.block("b3", LOOP)
    args = [source, output, workspace, mode, width]
    f.branch(
        f.compare("ge", index, width), "b5", args + [f.const(0)], "b4", args + [index]
    )
    source, output, workspace, mode, width, index = f.block("b4", LOOP)
    values = load_row(f, source, workspace, width, index)
    valid = f.both(
        *[
            f.compare("le", f.call(helper, value), f.const(bound))
            for helper, value, bound in zip(
                ("f3", "f3", "f4", "f4"), values, (Q - 1, Q, S, S), strict=True
            )
        ]
    )
    next_index = f.calc("int.add.checked", index, f.const(1))
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [mode, width, next_index], "b99", buffers)
    source, output, workspace, mode, width, index = f.block("b5", LOOP)
    args = [source, output, workspace, mode, width, index]
    f.branch(f.compare("ge", index, width), "b9", [output], "b6", args)
    source, output, workspace, mode, width, index = f.block("b6", LOOP)
    args = [source, output, workspace, mode, width, index]
    f.branch(f.compare("eq", mode, f.const(1)), "b7", args, "b8", args)
    source, output, workspace, mode, width, index = f.block("b7", LOOP)
    f.call("f7", output, index, f.const(0))
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, mode, width, next_index])
    source, output, workspace, mode, width, index = f.block("b8", LOOP)
    a, b, state, inputs = load_row(f, source, workspace, width, index)
    total = f.call("f5", f.const(1 << 40), a, state)
    total = f.call("f5", total, b, inputs)
    f.call("f7", output, index, f.call("f6", total))
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, mode, width, next_index])
    (output,) = f.block("b9", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    f.block("b99", BUFFERS)
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def read_long(function):
    f = function("f2", ["mutbuf", "u64"], "u64")
    buf, index = f.args
    offset = f.calc("int.mul.checked", index, f.const(4))
    value = f.const(0)
    for byte in range(4):
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        part = f.cast(f.op("u8", f"buffer.load({buf},{address})"))
        weighted = f.calc("int.mul.checked", part, f.const(1 << (8 * byte)))
        value = f.calc("int.add.checked", value, weighted)
    f.ret(value)
    return f.finish()


def absolute_long(function):
    f = function("f4", ["u64"], "u64")
    (raw,) = f.args
    negative = f.compare("ge", raw, f.const(1 << 31))
    magnitude = f.calc("int.sub.checked", f.const(1 << 32), raw)
    f.ret(f.op("u64", f"select({negative},{magnitude},{raw})"))
    return f.finish()


def accumulate(function):
    f = function("f5", ["u64", "u64", "u64"], "u64")
    accumulator, coefficient, state = f.args
    product = f.calc("int.mul.checked", f.call("f3", coefficient), f.call("f4", state))
    coefficient_sign, state_sign = f.const(1 << 15), f.const(1 << 31)
    first = f.both(
        f.compare("ge", coefficient, coefficient_sign),
        f.compare("lt", state, state_sign),
    )
    second = f.both(
        f.compare("lt", coefficient, coefficient_sign),
        f.compare("ge", state, state_sign),
    )
    negative = f.op("bool", f"bool.or({first},{second})")
    lower = f.calc("int.sub.checked", accumulator, product)
    upper = f.calc("int.add.checked", accumulator, product)
    f.ret(f.op("u64", f"select({negative},{lower},{upper})"))
    return f.finish()


def round_clip(function):
    f = function("f6", ["u64"], "u64")
    (total,) = f.args
    rounded = f.calc(
        "int.shr.checked",
        f.calc("int.add.checked", total, f.const(Q // 2)),
        f.const(12),
    )
    lower, upper = f.const((1 << 28) - S), f.const((1 << 28) + S)
    below = f.compare("lt", rounded, lower)
    clipped = f.op("u64", f"select({below},{lower},{rounded})")
    above = f.compare("gt", clipped, upper)
    clipped = f.op("u64", f"select({above},{upper},{clipped})")
    encoded = f.calc(
        "int.add.checked",
        f.calc("int.sub.checked", clipped, lower),
        f.const((1 << 32) - S),
    )
    f.ret(f.calc("bit.and", encoded, f.const((1 << 32) - 1)))
    return f.finish()


def store_long(function):
    f = function("f7", ["mutbuf", "u64", "u64"], "u64")
    buf, index, raw = f.args
    offset = f.calc("int.mul.checked", index, f.const(4))
    for byte in range(4):
        shifted = f.calc("int.shr.checked", raw, f.const(8 * byte))
        value = f.cast(f.calc("bit.and", shifted, f.const(255)), "u8")
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        f.lines.append(f"  _ = buffer.store({buf},{address},{value})")
    f.ret(raw)
    return f.finish()


def read_word(function):
    f = function("f8", ["mutbuf", "u64"], "u64")
    buf, index = f.args
    offset = f.cast(f.calc("int.mul.checked", index, f.const(8)), "usize")
    f.ret(f.op("u64", f"buffer.load.u64.le({buf},{offset})"))
    return f.finish()


def render(g_generator):
    original = dependency(g_generator)
    function = original["Function"]
    functions = [
        entry(function),
        original["read_short"]("f1", "readbuf"),
        read_long(function),
        original["absolute"](),
        absolute_long(function),
        accumulate(function),
        round_clip(function),
        store_long(function),
        read_word(function),
    ]
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--g-generator", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).with_name(MODULE + ".hepta")
    )
    args = parser.parse_args()
    raw = render(args.g_generator)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(raw)


if __name__ == "__main__":
    main()
