"""Generate the SSA for the bounded canonical FD static-link receipt emitter."""
from pathlib import Path
import json


class Function:
    def __init__(self, name, types, effects):
        self.index, self.lines = 0, []
        self.entry = [self.variable() for _ in types]
        params = ",".join(f"{v}:{t}" for v, t in zip(self.entry, types))
        self.lines += [f"fn {name}({params}) -> (u32) effects({effects}) entry(b0)", f"block b0({params})"]

    def variable(self):
        result = f"v{self.index}"
        self.index += 1
        return result

    def block(self, name, types):
        values = [self.variable() for _ in types]
        self.lines.append(f"block {name}(" + ",".join(f"{v}:{t}" for v, t in zip(values, types)) + ")")
        return values

    def op(self, kind, operation, *args, **attrs):
        value = self.variable() if kind else "_"
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs else ""
        self.lines.append(f"  {value}{':' + kind if kind else ''} = {operation}({','.join(args)}){suffix}")
        return value

    def const(self, kind, value):
        return self.op(kind, "const", value=value)

    def add(self, a, b):
        return self.op("usize", "int.add.checked", a, b)

    def at(self, base, offset):
        return self.add(base, self.const("usize", offset))

    def cast(self, kind, value):
        return self.op(kind, "int.cast", value, mode="wrap")

    def both(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.op("bool", "bool.and", result, value)
        return result

    def check(self, operation, value, kind, literal):
        return self.op("bool", "compare." + operation, value, self.const(kind, literal))

    def jump(self, name, *values):
        self.lines.append(f"  jump {name}({','.join(values)})")

    def branch(self, condition, yes, a, no, b):
        self.lines.append(f"  branch {condition} {yes}({','.join(a)}) {no}({','.join(b)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def call(self, name, *values):
        return self.op("u32", "call", *values, function=name)

    def finish(self):
        return "\n".join([*self.lines, "end"]) + "\n"


def program():
    functions = []
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "read,write,trap")
    src, out, work = f.entry
    n, cap, ws = [f.op("usize", "buffer.len", v) for v in (src, out, work)]
    valid = f.both(f.check("ge", n, "usize", 32), f.check("le", n, "usize", 65536),
                   f.check("le", cap, "usize", 65536), f.check("eq", ws, "usize", 0))
    f.branch(valid, "validate", [src, out], "invalid", [])
    src, out = f.block("validate", ["readbuf", "mutbuf"])
    needed = f.call("f1", src)
    f.branch(f.check("le", needed, "u32", 65536), "capacity", [src, out, needed], "invalid", [])
    src, out, needed = f.block("capacity", ["readbuf", "mutbuf", "u32"])
    f.branch(f.op("bool", "compare.ge", f.op("usize", "buffer.len", out), f.cast("usize", needed)),
             "emit", [src, out], "short", [])
    src, out = f.block("emit", ["readbuf", "mutbuf"])
    f.ret(f.call("f2", src, out))
    f.block("short", [])
    f.ret(f.const("u32", 0xfffffffe))
    f.block("invalid", [])
    f.ret(f.const("u32", 0xffffffff))
    functions.append(f.finish())

    f = Function("f1", ["readbuf"], "read,trap")
    src, = f.entry
    words = [f.op("u64", "buffer.load.u64.le", src, f.const("usize", i)) for i in (0, 8, 16, 24)]
    version, receipt, count, reserved = words
    valid = f.both(f.check("eq", version, "u64", 1), f.check("ge", receipt, "u64", 1),
                   f.check("le", receipt, "u64", 6), f.check("ge", count, "u64", 30),
                   f.check("le", count, "u64", 64), f.check("eq", reserved, "u64", 0))
    f.branch(valid, "loop", [src, f.cast("usize", count), f.const("usize", 32), f.const("usize", 28)], "invalid", [])
    src, remaining, pos, total = f.block("loop", ["readbuf", "usize", "usize", "usize"])
    f.branch(f.check("eq", remaining, "usize", 0), "end_input", [src, pos, total], "descriptor", [src, remaining, pos, total])
    src, remaining, pos, total = f.block("descriptor", ["readbuf", "usize", "usize", "usize"])
    f.branch(f.op("bool", "compare.le", f.at(pos, 16), f.op("usize", "buffer.len", src)),
             "lengths", [src, remaining, pos, total], "invalid", [])
    src, remaining, pos, total = f.block("lengths", ["readbuf", "usize", "usize", "usize"])
    keylen = f.op("u64", "buffer.load.u64.le", src, pos)
    vallen = f.op("u64", "buffer.load.u64.le", src, f.at(pos, 8))
    valid = f.both(f.check("ge", keylen, "u64", 1), f.check("le", keylen, "u64", 64),
                   f.check("ge", vallen, "u64", 1), f.check("le", vallen, "u64", 1024))
    f.branch(valid, "extent", [src, remaining, pos, total, f.cast("usize", keylen), f.cast("usize", vallen)], "invalid", [])
    src, remaining, pos, total, keylen, vallen = f.block("extent", ["readbuf", "usize", "usize", "usize", "usize", "usize"])
    end = f.add(f.add(f.at(pos, 16), keylen), vallen)
    next_total = f.add(f.add(f.at(total, 2), keylen), vallen)
    valid = f.both(f.op("bool", "compare.le", end, f.op("usize", "buffer.len", src)),
                   f.check("le", next_total, "usize", 65536))
    f.branch(valid, "characters", [src, remaining, pos, next_total, keylen, vallen, end], "invalid", [])
    src, remaining, pos, total, keylen, vallen, end = f.block("characters", ["readbuf", "usize", "usize", "usize", "usize", "usize", "usize"])
    keypos = f.at(pos, 16)
    key_ok = f.call("f3", src, keypos, keylen, f.const("u32", 1))
    value_ok = f.call("f3", src, f.add(keypos, keylen), vallen, f.const("u32", 0))
    unique = f.call("f4", src, pos, keylen)
    valid = f.both(*(f.check("eq", v, "u32", 1) for v in (key_ok, value_ok, unique)))
    next_remaining = f.op("usize", "int.sub.checked", remaining, f.const("usize", 1))
    f.branch(valid, "loop", [src, next_remaining, end, total], "invalid", [])
    src, pos, total = f.block("end_input", ["readbuf", "usize", "usize"])
    f.branch(f.op("bool", "compare.eq", pos, f.op("usize", "buffer.len", src)), "valid", [total], "invalid", [])
    total, = f.block("valid", ["usize"])
    f.ret(f.cast("u32", total))
    f.block("invalid", [])
    f.ret(f.const("u32", 0xffffffff))
    functions.append(f.finish())
    f = Function("f2", ["readbuf", "mutbuf"], "read,write,trap")
    src, out = f.entry
    for offset, value in ((0, 7595371866192375651), (8, 7022364357772586593), (16, 7741240722835335540)):
        f.call("f6", out, f.const("usize", offset), f.const("u64", value))
    version = f.op("u64", "buffer.load.u64.le", src, f.const("usize", 8))
    digit = f.op("u64", "int.add.checked", version, f.const("u64", 48))
    f.op(None, "buffer.store", out, f.const("usize", 24), f.const("u8", 46))
    f.op(None, "buffer.store", out, f.const("usize", 25), f.const("u8", 118))
    f.op(None, "buffer.store", out, f.const("usize", 26), f.cast("u8", digit))
    f.op(None, "buffer.store", out, f.const("usize", 27), f.const("u8", 10))
    count = f.cast("usize", f.op("u64", "buffer.load.u64.le", src, f.const("usize", 16)))
    f.jump("loop", src, out, count, f.const("usize", 32), f.const("usize", 28))
    src, out, remaining, pos, at = f.block("loop", ["readbuf", "mutbuf", "usize", "usize", "usize"])
    f.branch(f.check("eq", remaining, "usize", 0), "done", [at], "field", [src, out, remaining, pos, at])
    src, out, remaining, pos, at = f.block("field", ["readbuf", "mutbuf", "usize", "usize", "usize"])
    kl = f.cast("usize", f.op("u64", "buffer.load.u64.le", src, pos))
    vl = f.cast("usize", f.op("u64", "buffer.load.u64.le", src, f.at(pos, 8)))
    kp = f.at(pos, 16)
    f.call("f7", src, kp, out, at, kl)
    equal = f.add(at, kl)
    f.op(None, "buffer.store", out, equal, f.const("u8", 61))
    vp, value_out = f.add(kp, kl), f.at(equal, 1)
    f.call("f7", src, vp, out, value_out, vl)
    newline = f.add(value_out, vl)
    f.op(None, "buffer.store", out, newline, f.const("u8", 10))
    f.jump("loop", src, out, f.op("usize", "int.sub.checked", remaining, f.const("usize", 1)), f.add(vp, vl), f.at(newline, 1))
    total, = f.block("done", ["usize"])
    f.ret(f.cast("u32", total))
    functions.append(f.finish())
    f = Function("f3", ["readbuf", "usize", "usize", "u32"], "read,trap")
    src, offset, length, key = f.entry
    f.jump("loop", src, offset, length, key, f.const("usize", 0))
    src, offset, length, key, i = f.block("loop", ["readbuf", "usize", "usize", "u32", "usize"])
    f.branch(f.op("bool", "compare.lt", i, length), "byte", [src, offset, length, key, i], "valid", [])
    src, offset, length, key, i = f.block("byte", ["readbuf", "usize", "usize", "u32", "usize"])
    char = f.op("u8", "buffer.load", src, f.add(offset, i))
    letter = f.both(f.check("ge", char, "u8", 97), f.check("le", char, "u8", 122))
    digit = f.both(f.check("ge", char, "u8", 48), f.check("le", char, "u8", 57))
    rest = f.op("bool", "bool.or", letter, f.op("bool", "bool.or", digit, f.check("eq", char, "u8", 95)))
    key_ok = f.op("bool", "select", f.check("eq", i, "usize", 0), letter, rest)
    printable = f.both(f.check("ge", char, "u8", 32), f.check("le", char, "u8", 126))
    ok = f.op("bool", "select", f.check("eq", key, "u32", 1), key_ok, printable)
    f.branch(ok, "loop", [src, offset, length, key, f.at(i, 1)], "invalid", [])
    f.block("valid", [])
    f.ret(f.const("u32", 1))
    f.block("invalid", [])
    f.ret(f.const("u32", 0))
    functions.append(f.finish())

    f = Function("f4", ["readbuf", "usize", "usize"], "read,trap")
    src, current, keylen = f.entry
    f.jump("loop", src, current, keylen, f.const("usize", 32))
    src, current, keylen, prev = f.block("loop", ["readbuf", "usize", "usize", "usize"])
    f.branch(f.op("bool", "compare.lt", prev, current), "prior", [src, current, keylen, prev], "valid", [])
    src, current, keylen, prev = f.block("prior", ["readbuf", "usize", "usize", "usize"])
    pk = f.cast("usize", f.op("u64", "buffer.load.u64.le", src, prev))
    pv = f.cast("usize", f.op("u64", "buffer.load.u64.le", src, f.at(prev, 8)))
    nxt = f.add(f.add(f.at(prev, 16), pk), pv)
    f.branch(f.op("bool", "compare.eq", pk, keylen), "compare", [src, current, keylen, prev, nxt], "loop", [src, current, keylen, nxt])
    src, current, keylen, prev, nxt = f.block("compare", ["readbuf", "usize", "usize", "usize", "usize"])
    same = f.call("f5", src, f.at(current, 16), f.at(prev, 16), keylen)
    f.branch(f.check("eq", same, "u32", 1), "duplicate", [], "loop", [src, current, keylen, nxt])
    f.block("duplicate", [])
    f.ret(f.const("u32", 0))
    f.block("valid", [])
    f.ret(f.const("u32", 1))
    functions.append(f.finish())

    f = Function("f5", ["readbuf", "usize", "usize", "usize"], "read,trap")
    src, a, b, length = f.entry
    f.jump("loop", src, a, b, length, f.const("usize", 0))
    src, a, b, length, i = f.block("loop", ["readbuf", "usize", "usize", "usize", "usize"])
    f.branch(f.op("bool", "compare.lt", i, length), "byte", [src, a, b, length, i], "equal", [])
    src, a, b, length, i = f.block("byte", ["readbuf", "usize", "usize", "usize", "usize"])
    av = f.op("u8", "buffer.load", src, f.add(a, i))
    bv = f.op("u8", "buffer.load", src, f.add(b, i))
    f.branch(f.op("bool", "compare.eq", av, bv), "loop", [src, a, b, length, f.at(i, 1)], "different", [])
    f.block("equal", [])
    f.ret(f.const("u32", 1))
    f.block("different", [])
    f.ret(f.const("u32", 0))
    functions.append(f.finish())

    f = Function("f6", ["mutbuf", "usize", "u64"], "write,trap")
    out, at, value = f.entry
    f.jump("loop", out, at, value, f.const("u64", 0))
    out, at, value, i = f.block("loop", ["mutbuf", "usize", "u64", "u64"])
    f.branch(f.check("lt", i, "u64", 8), "byte", [out, at, value, i], "done", [])
    out, at, value, i = f.block("byte", ["mutbuf", "usize", "u64", "u64"])
    shift = f.op("u64", "int.mul.checked", i, f.const("u64", 8))
    byte = f.cast("u8", f.op("u64", "int.shr.checked", value, shift))
    f.op(None, "buffer.store", out, f.add(at, f.cast("usize", i)), byte)
    f.jump("loop", out, at, value, f.op("u64", "int.add.checked", i, f.const("u64", 1)))
    f.block("done", [])
    f.ret(f.const("u32", 8))
    functions.append(f.finish())

    f = Function("f7", ["readbuf", "usize", "mutbuf", "usize", "usize"], "read,write,trap")
    src, source, out, target, length = f.entry
    f.jump("loop", src, source, out, target, length, f.const("usize", 0))
    src, source, out, target, length, i = f.block("loop", ["readbuf", "usize", "mutbuf", "usize", "usize", "usize"])
    f.branch(f.op("bool", "compare.lt", i, length), "byte", [src, source, out, target, length, i], "done", [length])
    src, source, out, target, length, i = f.block("byte", ["readbuf", "usize", "mutbuf", "usize", "usize", "usize"])
    byte = f.op("u8", "buffer.load", src, f.add(source, i))
    f.op(None, "buffer.store", out, f.add(target, i), byte)
    f.jump("loop", src, source, out, target, length, f.at(i, 1))
    length, = f.block("done", ["usize"])
    f.ret(f.cast("u32", length))
    functions.append(f.finish())
    return ("hia-asm.v1 hepta.hia.program.v9 codex_native_fd_link_receipt\n" + "".join(functions)).encode()


if __name__ == "__main__":
    Path(__file__).with_name("emit.hepta").write_bytes(program())
