"""Emit a bounded scalar Q24 ring using the already qualified HIA three-buffer ABI."""

from pathlib import Path
from emitter import Function

MODULE = "cell_ring_delay_q24"
MAGIC, LIMIT, MAX = 0x4845505441444C31, 8 << 24, (1 << 63) - 1
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
BASE, LOOP = BUFFERS + ["u64"], BUFFERS + ["u64", "u64"]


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


def wrap_once(f, value, capacity):
    subtract = choose(f, f.compare("ge", value, capacity), capacity, f.const(0))
    return f.calc("int.sub.checked", value, subtract)


def entry():
    f = Function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    checks = [f.compare("ge", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(64)) for buf in (source, workspace)]
    f.branch(f.both(*checks), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    checks = [f.compare("eq", s[0], f.const(MAGIC)), f.compare("eq", c[0], f.const(MAGIC)),
              f.compare("ge", s[1], f.const(1)), f.compare("le", s[1], f.const(64)),
              f.compare("gt", s[1], s[6]), f.compare("le", s[7], s[1]),
              f.compare("ge", c[1], f.const(1)), f.compare("le", c[1], f.const(3)),
              f.compare("gt", s[1], c[7]),
              either(f, f.compare("eq", c[1], f.const(2)), f.compare("eq", c[7], f.const(0)))]
    for value, lower in [(s[2], 1), (s[3], 1), (s[4], 0), (s[5], 0),
                         (c[2], 1), (c[3], 1), (c[4], 0), (c[5], 1), (c[6], 1)]:
        checks.extend([f.compare("ge", value, f.const(lower)), f.compare("le", value, f.const(MAX))])
    f.branch(f.both(*checks), "b2", [source, output, workspace, s[1]], "b99", [])
    source, output, workspace, capacity = f.block("b2", BASE)
    s = header(f, "f1", source)
    payload = f.calc("int.mul.checked", capacity, f.const(4))
    checks = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), length)
              for buf, length in ((source, f.calc("int.add.checked", f.const(64), payload)),
                                  (workspace, f.const(72)),
                                  (output, f.calc("int.add.checked", f.const(84), payload)))]
    full = f.compare("eq", s[7], capacity)
    minimum_pushes = choose(f, full, f.calc("int.add.checked", capacity, s[6]), s[7])
    minimum_steps = f.calc("int.add.checked", f.calc("int.sub.checked", s[3], f.const(1)), minimum_pushes)
    fresh = f.both(*[f.compare("eq", s[index], f.const(value)) for index, value in ((3, 1), (5, 0), (6, 0), (7, 0))])
    checks.extend([f.compare("ge", s[5], s[4]), f.compare("le", minimum_steps, s[4]),
                   either(f, full, f.compare("eq", s[6], s[7])),
                   either(f, f.compare("ne", s[4], f.const(0)), fresh)])
    f.branch(f.both(*checks), "b3", [source, output, workspace, capacity], "b99", [])
    source, output, workspace, capacity = f.block("b3", BASE)
    incoming = signed_call(f, "f4", workspace, f.const(16))
    reserved = signed_call(f, "f4", workspace, f.const(17))
    op = f.call("f2", workspace, f.const(1))
    zero = f.cast(f.const(0), "i64")
    checks = [bounded(f, incoming), f.compare("eq", reserved, zero),
              either(f, f.compare("eq", op, f.const(1)), f.compare("eq", incoming, zero))]
    f.branch(f.both(*checks), "b4", [source, output, workspace, capacity, f.const(0)], "b99", [])
    source, output, workspace, capacity, index = f.block("b4", LOOP)
    f.branch(f.compare("ge", index, capacity), "b6", [source, output, workspace, capacity],
             "b5", [source, output, workspace, capacity, index])
    source, output, workspace, capacity, index = f.block("b5", LOOP)
    stored = signed_call(f, "f3", source, f.calc("int.add.checked", f.const(16), index))
    count = f.call("f1", source, f.const(7))
    occupied = f.compare("gt", count, index)
    checks = [bounded(f, stored), either(f, occupied, f.compare("eq", stored, f.cast(f.const(0), "i64")))]
    f.branch(f.both(*checks), "b4", [source, output, workspace, capacity, f.calc("int.add.checked", index, f.const(1))], "b99", [])
    source, output, workspace, capacity = f.block("b6", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    f.branch(f.both(*[f.compare("eq", s[i], c[i]) for i in (2, 3, 4)]),
             "b7", [source, output, workspace, capacity], "b98", [])
    source, output, workspace, capacity = f.block("b7", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    exhausted = either(f, f.compare("eq", s[4], f.const(MAX)),
                       f.both(f.compare("eq", c[1], f.const(3)), f.compare("eq", s[3], f.const(MAX))))
    f.branch(exhausted, "b96", [], "b8", [source, output, workspace, capacity])
    source, output, workspace, capacity = f.block("b8", BASE)
    previous, sequence = f.call("f1", source, f.const(5)), f.call("f2", workspace, f.const(5))
    f.branch(f.compare("gt", sequence, previous), "b9", [source, output, workspace, capacity], "b98", [])
    source, output, workspace, capacity = f.block("b9", BASE)
    c = header(f, "f2", workspace)
    increment = choose(f, f.compare("eq", c[1], f.const(3)), f.const(1), f.const(0))
    f.branch(f.compare("eq", c[6], f.calc("int.add.checked", c[3], increment)),
             "b10", [source, output, workspace, capacity], "b99", [])
    source, output, workspace, capacity = f.block("b10", BASE)
    s, c = header(f, "f1", source), header(f, "f2", workspace)
    is_push, is_read, is_reset = [f.compare("eq", c[1], f.const(op)) for op in (1, 2, 3)]
    next_head = wrap_once(f, f.calc("int.add.checked", s[6], f.const(1)), capacity)
    next_count = choose(f, f.compare("gt", capacity, s[7]), f.calc("int.add.checked", s[7], f.const(1)), capacity)
    head = choose(f, is_push, next_head, choose(f, is_reset, f.const(0), s[6]))
    count = choose(f, is_push, next_count, choose(f, is_reset, f.const(0), s[7]))
    read_valid = f.both(is_read, f.compare("gt", s[7], c[7]))
    # head + C - 1 - lag is in [0, 2C-2]; select the subtraction amount first.
    raw = f.calc("int.sub.checked", f.calc("int.sub.checked", f.calc("int.add.checked", s[6], capacity), f.const(1)), c[7])
    read_index = wrap_once(f, raw, capacity)
    selected = signed_call(f, "f3", source, f.calc("int.add.checked", f.const(16), read_index))
    value = choose(f, read_valid, selected, f.cast(f.const(0), "i64"), "i64")
    words = [choose(f, read_valid, f.const(1), f.const(0)), choose(f, is_read, s[3], f.const(0)),
             f.const(MAGIC), capacity, s[2], c[6], f.calc("int.add.checked", s[4], f.const(1)), c[5], head, count]
    # The entire source/command and every derived address/value are valid before the first store.
    for index, word in enumerate(words):
        f.call("f5", output, f.const(index), word)
    f.call("f6", output, f.calc("int.add.checked", f.const(20), capacity), f.cast(value))
    f.jump("b11", [source, output, workspace, capacity, f.const(0)])
    source, output, workspace, capacity, index = f.block("b11", LOOP)
    f.branch(f.compare("ge", index, capacity), "b13", [output], "b12", [source, output, workspace, capacity, index])
    source, output, workspace, capacity, index = f.block("b12", LOOP)
    stored = signed_call(f, "f3", source, f.calc("int.add.checked", f.const(16), index))
    incoming = signed_call(f, "f4", workspace, f.const(16))
    op, old_head = f.call("f2", workspace, f.const(1)), f.call("f1", source, f.const(6))
    retained = choose(f, f.compare("eq", op, f.const(3)), f.cast(f.const(0), "i64"), stored, "i64")
    write_slot = f.both(f.compare("eq", op, f.const(1)), f.compare("eq", index, old_head))
    value = choose(f, write_slot, incoming, retained, "i64")
    f.call("f6", output, f.calc("int.add.checked", f.const(20), index), f.cast(value))
    f.jump("b11", [source, output, workspace, capacity, f.calc("int.add.checked", index, f.const(1))])
    output, = f.block("b13", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    for block, code in (("b96", 0xFFFFFFFC), ("b98", 0xFFFFFFFE), ("b99", 0xFFFFFFFF)):
        f.block(block, [])
        f.ret(f.cast(f.const(code), "u32"))
    return f.finish()


def load(name, kind, size):
    f = Function(name, [kind, "u64"], "u64" if size == 8 else "i64")
    buf, index = f.args
    offset = f.calc("int.mul.checked", index, f.const(size))
    if size == 8:
        f.ret(f.op("u64", f"buffer.load.u64.le({buf},{f.cast(offset, 'usize')})"))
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
