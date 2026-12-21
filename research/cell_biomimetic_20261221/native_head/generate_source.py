"""Emit an exact bounded Q24 affine head using existing qualified HIA operations."""

from pathlib import Path

from emitter import Function

MODULE = "cell_head_affine_q24"
Q, LIMIT = 1 << 24, 8 << 24
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
BASE = BUFFERS + ["u64", "u64"]
LOOP = BASE + ["u64"]


def signed(f, operation, *values):
    return f.op("i64", f"{operation}({','.join(values)})")


def integer(f, value):
    raw = f.cast(f.const(abs(value)), "i64")
    return raw if value >= 0 else signed(f, "int.sub.checked", f.cast(f.const(0), "i64"), raw)


def call_signed(f, name, *values):
    return f.op("i64", f'call({",".join(values)}) {{"function":"{name}"}}')


def in_range(f, value):
    return f.both(f.compare("ge", value, integer(f, -LIMIT)), f.compare("le", value, integer(f, LIMIT)))


def entry():
    f = Function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    length = f.cast(f.op("usize", f"buffer.len({workspace})"))
    f.branch(f.compare("ge", length, f.const(32)), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    version, width, actions = [f.call("f3", workspace, f.const(index)) for index in range(3)]
    threshold = f.cast(f.call("f3", workspace, f.const(3)), "i64")
    valid = f.both(
        f.compare("eq", version, f.const(1)),
        f.compare("ge", width, f.const(1)), f.compare("le", width, f.const(64)),
        f.compare("ge", actions, f.const(1)), f.compare("le", actions, f.const(16)),
        f.compare("ge", threshold, integer(f, 0)), f.compare("le", threshold, integer(f, LIMIT)),
    )
    f.branch(valid, "b2", [source, output, workspace, width, actions], "b99", [])
    source, output, workspace, width, actions = f.block("b2", BASE)
    rows = f.calc("int.add.checked", actions, f.const(2))
    parameters = f.calc("int.mul.checked", rows, f.calc("int.add.checked", width, f.const(1)))
    lengths = []
    for buffer, expected in (
        (source, f.calc("int.mul.checked", parameters, f.const(4))),
        (workspace, f.calc("int.add.checked", f.const(32), f.calc("int.mul.checked", width, f.const(4)))),
        (output, f.calc("int.mul.checked", f.calc("int.add.checked", actions, f.const(3)), f.const(8))),
    ):
        lengths.append(f.compare("eq", f.cast(f.op("usize", f"buffer.len({buffer})")), expected))
    f.branch(f.both(*lengths), "b3", [source, output, workspace, width, actions, f.const(0)], "b99", [])
    source, output, workspace, width, actions, index = f.block("b3", LOOP)
    count = f.calc("int.mul.checked", f.calc("int.add.checked", actions, f.const(2)), f.calc("int.add.checked", width, f.const(1)))
    base = [source, output, workspace, width, actions]
    f.branch(f.compare("ge", index, count), "b5", base + [f.const(0)], "b4", base + [index])
    source, output, workspace, width, actions, index = f.block("b4", LOOP)
    value = call_signed(f, "f1", source, index)
    f.branch(in_range(f, value), "b3", [source, output, workspace, width, actions, f.calc("int.add.checked", index, f.const(1))], "b99", [])
    source, output, workspace, width, actions, index = f.block("b5", LOOP)
    base = [source, output, workspace, width, actions]
    f.branch(f.compare("ge", index, width), "b7", base + [f.const(0)], "b6", base + [index])
    source, output, workspace, width, actions, index = f.block("b6", LOOP)
    value = call_signed(f, "f2", workspace, f.calc("int.add.checked", f.const(8), index))
    f.branch(in_range(f, value), "b5", [source, output, workspace, width, actions, f.calc("int.add.checked", index, f.const(1))], "b99", [])
    source, output, workspace, width, actions, row = f.block("b7", LOOP)
    base = [source, output, workspace, width, actions]
    rows = f.calc("int.add.checked", actions, f.const(2))
    f.branch(f.compare("ge", row, rows), "b10", base + [f.const(0), integer(f, 0)], "b8", base + [row])
    source, output, workspace, width, actions, row = f.block("b8", LOOP)
    score = call_signed(f, "f5", source, workspace, width, actions, row)
    not_uncertainty = f.compare("ne", row, f.calc("int.add.checked", actions, f.const(1)))
    nonnegative = f.compare("ge", score, integer(f, 0))
    uncertainty_valid = f.op("bool", f"bool.or({not_uncertainty},{nonnegative})")
    f.branch(f.both(in_range(f, score), uncertainty_valid), "b7", [source, output, workspace, width, actions, f.calc("int.add.checked", row, f.const(1))], "b98", [])
    source, output, workspace, width, actions, row, previous = f.block("b10", LOOP + ["i64"])
    rows = f.calc("int.add.checked", actions, f.const(2))
    f.branch(f.compare("ge", row, rows), "b12", [output, workspace, previous], "b11", [source, output, workspace, width, actions, row])
    source, output, workspace, width, actions, row = f.block("b11", LOOP)
    score = call_signed(f, "f5", source, workspace, width, actions, row)
    f.call("f4", output, row, f.cast(score))
    f.jump("b10", [source, output, workspace, width, actions, f.calc("int.add.checked", row, f.const(1)), score])
    output, workspace, uncertainty = f.block("b12", ["mutbuf", "mutbuf", "i64"])
    threshold = f.cast(f.call("f3", workspace, f.const(3)), "i64")
    abstain = f.compare("gt", uncertainty, threshold)
    one, zero = f.const(1), f.const(0)
    flag = f.op("u64", f"select({abstain},{one},{zero})")
    length = f.cast(f.op("usize", f"buffer.len({output})"))
    flag_index = f.calc("int.sub.checked", f.calc("int.shr.checked", length, f.const(3)), f.const(1))
    f.call("f4", output, flag_index, flag)
    f.ret(f.cast(length, "u32"))
    for block, code in (("b98", 0xFFFFFFFE), ("b99", 0xFFFFFFFF)):
        f.block(block, [])
        f.ret(f.cast(f.const(code), "u32"))
    return f.finish()


def read_i32(name, buffer_kind):
    f = Function(name, [buffer_kind, "u64"], "i64")
    buffer, index = f.args
    offset = f.calc("int.mul.checked", index, f.const(4))
    raw = f.const(0)
    for byte in range(4):
        address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
        value = f.cast(f.op("u8", f"buffer.load({buffer},{address})"))
        raw = f.calc("bit.or", raw, f.calc("int.shl.checked", value, f.const(8 * byte)))
    f.ret(f.cast(f.cast(raw, "i32"), "i64"))
    return f.finish()


def load_header():
    f = Function("f3", ["mutbuf", "u64"], "u64")
    buffer, index = f.args
    offset = f.cast(f.calc("int.mul.checked", index, f.const(8)), "usize")
    f.ret(f.op("u64", f"buffer.load.u64.le({buffer},{offset})"))
    return f.finish()


def store_output():
    f = Function("f4", ["mutbuf", "u64", "u64"], "u64")
    buffer, index, value = f.args
    offset = f.cast(f.calc("int.mul.checked", index, f.const(8)), "usize")
    f.lines.append(f"  _ = buffer.store.u64.le({buffer},{offset},{value})")
    f.ret(value)
    return f.finish()


def score_row():
    types = ["readbuf", "mutbuf", "u64", "u64", "u64"]
    f = Function("f5", types, "i64")
    source, workspace, width, actions, row = f.args
    bias_index = f.calc("int.add.checked", f.calc("int.mul.checked", f.calc("int.add.checked", actions, f.const(2)), width), row)
    bias = call_signed(f, "f1", source, bias_index)
    total = signed(f, "int.mul.checked", bias, integer(f, Q))
    f.jump("b1", [source, workspace, width, actions, row, f.const(0), total])
    source, workspace, width, actions, row, index, total = f.block("b1", types + ["u64", "i64"])
    args = [source, workspace, width, actions, row, index, total]
    f.branch(f.compare("ge", index, width), "b3", [total], "b2", args)
    source, workspace, width, actions, row, index, total = f.block("b2", types + ["u64", "i64"])
    weight_index = f.calc("int.add.checked", f.calc("int.mul.checked", row, width), index)
    weight = call_signed(f, "f1", source, weight_index)
    feature = call_signed(f, "f2", workspace, f.calc("int.add.checked", f.const(8), index))
    total = signed(f, "int.add.checked", total, signed(f, "int.mul.checked", weight, feature))
    f.jump("b1", [source, workspace, width, actions, row, f.calc("int.add.checked", index, f.const(1)), total])
    total, = f.block("b3", ["i64"])
    zero = integer(f, 0)
    negative = f.compare("lt", total, zero)
    negated = signed(f, "int.sub.checked", zero, total)
    magnitude = f.op("i64", f"select({negative},{negated},{total})")
    quotient = f.cast(f.calc("int.shr.checked", f.cast(magnitude), f.const(24)), "i64")
    negated = signed(f, "int.sub.checked", zero, quotient)
    f.ret(f.op("i64", f"select({negative},{negated},{quotient})"))
    return f.finish()


def render():
    return "\n".join([f"hia-asm.v1 hepta.hia.program.v9 {MODULE}", entry(), read_i32("f1", "readbuf"), read_i32("f2", "mutbuf"), load_header(), store_output(), score_row()]) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
