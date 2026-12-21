"""Emit the persistent Q24 register using only the previously qualified HIA ABI."""

from pathlib import Path
from emitter import Function

MODULE = "cell_persistent_register_q24"
LIMIT, MAX = 8 << 24, (1 << 63) - 1
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
BASE = BUFFERS + ["u64"]
LOOP = BASE + ["u64"]


def either(f, a, b):
    return f.op("bool", f"bool.or({a},{b})")


def choose(f, condition, yes, no, kind="u64"):
    return f.op(kind, f"select({condition},{yes},{no})")


def header(f, name, buffer):
    return [f.call(name, buffer, f.const(index)) for index in range(8)]


def signed_call(f, name, buffer, index):
    return f.op("i64", f'call({buffer},{index}) {{"function":"{name}"}}')


def bounded(f, value):
    zero, limit = f.cast(f.const(0), "i64"), f.cast(f.const(LIMIT), "i64")
    negative = f.op("i64", f"int.sub.checked({zero},{limit})")
    return f.both(f.compare("ge", value, negative), f.compare("le", value, limit))


def entry():
    f = Function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    valid = [f.compare("ge", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(64)) for buf in (source, workspace)]
    f.branch(f.both(*valid), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    checks = [f.compare("eq", s[0], f.const(1)), f.compare("eq", c[0], f.const(1)),
              f.compare("ge", s[1], f.const(1)), f.compare("le", s[1], f.const(64)),
              f.compare("le", s[6], f.const(1)), f.compare("eq", s[7], f.const(0)),
              f.compare("eq", c[7], f.const(0)), f.compare("ge", c[1], f.const(1)),
              f.compare("le", c[1], f.const(4))]
    for value, lower in [(s[2], 1), (s[3], 1), (s[4], 0), (s[5], 0),
                         (c[2], 1), (c[3], 1), (c[4], 0), (c[5], 1), (c[6], 1)]:
        checks.extend([f.compare("ge", value, f.const(lower)), f.compare("le", value, f.const(MAX))])
    f.branch(f.both(*checks), "b2", [source, output, workspace, s[1]], "b99", [])
    source, output, workspace, width = f.block("b2", BASE)
    s = header(f, "f1", source)
    count = f.calc("int.mul.checked", width, f.const(4))
    size = f.calc("int.add.checked", f.const(64), count)
    expected = f.calc("int.add.checked", f.const(80), f.calc("int.mul.checked", width, f.const(8)))
    checks = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), length)
              for buf, length in ((source, size), (workspace, size), (output, expected))]
    fresh = f.both(f.compare("eq", s[3], f.const(1)), f.compare("eq", s[5], f.const(0)), f.compare("eq", s[6], f.const(0)))
    checks.extend([f.compare("ge", s[5], s[4]), f.compare("le", s[3], f.calc("int.add.checked", s[4], f.const(1))),
                   either(f, f.compare("ne", s[4], f.const(0)), fresh)])
    f.branch(f.both(*checks), "b3", [source, output, workspace, width, f.const(0)], "b99", [])
    source, output, workspace, width, index = f.block("b3", LOOP)
    base = [source, output, workspace, width]
    f.branch(f.compare("ge", index, width), "b5", base, "b4", base + [index])
    source, output, workspace, width, index = f.block("b4", LOOP)
    position = f.calc("int.add.checked", f.const(16), index)
    stored, incoming = signed_call(f, "f3", source, position), signed_call(f, "f4", workspace, position)
    present, op = f.call("f1", source, f.const(6)), f.call("f2", workspace, f.const(1))
    zero = f.cast(f.const(0), "i64")
    valid = f.both(bounded(f, stored), bounded(f, incoming),
                   either(f, f.compare("ne", present, f.const(0)), f.compare("eq", stored, zero)),
                   either(f, f.compare("eq", op, f.const(1)), f.compare("eq", incoming, zero)))
    f.branch(valid, "b3", [source, output, workspace, width, f.calc("int.add.checked", index, f.const(1))], "b99", [])
    source, output, workspace, width = f.block("b5", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    f.branch(f.both(*[f.compare("eq", s[i], c[i]) for i in (2, 3, 4)]), "b6", [source, output, workspace, width], "b98", [])
    source, output, workspace, width = f.block("b6", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    exhausted = either(f, f.compare("eq", s[4], f.const(MAX)), f.both(f.compare("eq", c[1], f.const(4)), f.compare("eq", s[3], f.const(MAX))))
    f.branch(exhausted, "b96", [], "b7", [source, output, workspace, width])
    source, output, workspace, width = f.block("b7", BASE)
    previous, sequence = f.call("f1", source, f.const(5)), f.call("f2", workspace, f.const(5))
    f.branch(f.compare("gt", sequence, previous), "b8", [source, output, workspace, width], "b98", [])
    source, output, workspace, width = f.block("b8", BASE)
    c = header(f, "f2", workspace)
    increment = choose(f, f.compare("eq", c[1], f.const(4)), f.const(1), f.const(0))
    f.branch(f.compare("eq", c[6], f.calc("int.add.checked", c[3], increment)), "b9", [source, output, workspace, width], "b99", [])
    source, output, workspace, width = f.block("b9", BASE)
    op, present = f.call("f2", workspace, f.const(1)), f.call("f1", source, f.const(6))
    occupied = f.both(f.compare("eq", op, f.const(1)), f.compare("eq", present, f.const(1)))
    f.branch(occupied, "b97", [], "b10", [source, output, workspace, width])
    source, output, workspace, width = f.block("b10", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    is_read, is_write, is_reset = [f.compare("eq", c[1], f.const(op)) for op in (3, 1, 4)]
    present = choose(f, is_write, f.const(1), choose(f, is_reset, f.const(0), s[6]))
    words = [choose(f, is_read, s[6], f.const(0)), choose(f, is_read, s[3], f.const(0)),
             f.const(1), width, s[2], c[6], f.calc("int.add.checked", s[4], f.const(1)), c[5], present, f.const(0)]
    for index, value in enumerate(words):
        f.call("f5", output, f.const(index), value)
    f.jump("b11", [source, output, workspace, width, f.const(0)])
    source, output, workspace, width, index = f.block("b11", LOOP)
    f.branch(f.compare("ge", index, width), "b13", [output], "b12", [source, output, workspace, width, index])
    source, output, workspace, width, index = f.block("b12", LOOP)
    position = f.calc("int.add.checked", f.const(16), index)
    stored, incoming = signed_call(f, "f3", source, position), signed_call(f, "f4", workspace, position)
    op = f.call("f2", workspace, f.const(1))
    zero = f.cast(f.const(0), "i64")
    retained = choose(f, f.compare("eq", op, f.const(4)), zero, stored, "i64")
    value = choose(f, f.compare("eq", op, f.const(1)), incoming, retained, "i64")
    read = choose(f, f.compare("eq", op, f.const(3)), stored, zero, "i64")
    target = f.calc("int.add.checked", f.const(20), index)
    f.call("f6", output, target, f.cast(value))
    f.call("f6", output, f.calc("int.add.checked", target, width), f.cast(read))
    f.jump("b11", [source, output, workspace, width, f.calc("int.add.checked", index, f.const(1))])
    output, = f.block("b13", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    for block, code in (("b96", 0xFFFFFFFC), ("b97", 0xFFFFFFFD), ("b98", 0xFFFFFFFE), ("b99", 0xFFFFFFFF)):
        f.block(block, [])
        f.ret(f.cast(f.const(code), "u32"))
    return f.finish()


def load(name, kind, size):
    f = Function(name, [kind, "u64"], "u64" if size == 8 else "i64")
    buf, index = f.args
    offset = f.calc("int.mul.checked", index, f.const(size))
    if size == 8:
        address = f.cast(offset, "usize")
        f.ret(f.op("u64", f"buffer.load.u64.le({buf},{address})"))
    else:
        raw = f.const(0)
        for byte in range(4):
            address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
            value = f.cast(f.op("u8", f"buffer.load({buf},{address})"))
            raw = f.calc("bit.or", raw, f.calc("int.shl.checked", value, f.const(8 * byte)))
        f.ret(f.cast(f.cast(raw, "i32"), "i64"))
    return f.finish()


def store(name, size):
    f = Function(name, ["mutbuf", "u64", "u64"], "u64")
    buf, index, value = f.args
    offset = f.calc("int.mul.checked", index, f.const(size))
    if size == 8:
        address = f.cast(offset, "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({buf},{address},{value})")
    else:
        for byte in range(4):
            address = f.cast(f.calc("int.add.checked", offset, f.const(byte)), "usize")
            part = f.cast(f.calc("int.shr.checked", value, f.const(8 * byte)), "u8")
            f.lines.append(f"  _ = buffer.store({buf},{address},{part})")
    f.ret(value)
    return f.finish()


def render():
    functions = [entry(), load("f1", "readbuf", 8), load("f2", "mutbuf", 8),
                 load("f3", "readbuf", 4), load("f4", "mutbuf", 4), store("f5", 8), store("f6", 4)]
    return "\n".join([f"hia-asm.v1 hepta.hia.program.v9 {MODULE}", *functions]) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
