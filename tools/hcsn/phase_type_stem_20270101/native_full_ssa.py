"""Small textual SSA writer for this fixed numerical profile, not a compiler."""

import json
import struct


def f64_bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def f32_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


class Function:
    def __init__(self, name, types, returns):
        self.counter = 0
        self.lines = []
        self.args = self.names(types)
        self.lines.append(f"fn {name}({self.typed(self.args, types)}) -> "
                          f"({','.join(returns)}) effects(read,write,trap) entry(entry)")
        self.lines.append(f"block entry({self.typed(self.args, types)})")

    def names(self, types):
        values = [f"v{n}" for n in range(self.counter, self.counter + len(types))]
        self.counter += len(types)
        return values

    @staticmethod
    def typed(names, types):
        return ",".join(f"{name}:{typ}" for name, typ in zip(names, types))

    def block(self, label, types=()):
        values = self.names(types)
        self.lines.append(f"block {label}({self.typed(values, types)})")
        return values

    def op(self, opcode, args=(), types=("u64",), **attrs):
        values = self.names(types)
        left = self.typed(values, types) if values else "_"
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs else ""
        self.lines.append(f"  {left} = {opcode}({','.join(args)}){suffix}")
        return values[0] if len(values) == 1 else values

    def const(self, value, typ="u64"):
        return self.op("const", types=(typ,), value=value)

    def real(self, value):
        return self.const(f64_bits(value))

    def call(self, name, args, count=1, typ="u64"):
        return self.op("call", args, (typ,) * count, function=name)

    def compare(self, kind, left, right):
        return self.op("compare." + kind, (left, right), ("bool",))

    def both(self, tests):
        value = tests[0]
        for test in tests[1:]:
            value = self.op("bool.and", (value, test), ("bool",))
        return value

    def load(self, data, offset):
        return self.op("buffer.load.u64.le", (data, self.const(offset, "usize")))

    def jump(self, label, args=()):
        self.lines.append(f"  jump {label}({','.join(args)})")

    def branch(self, condition, yes, yes_args, no, no_args=()):
        self.lines.append(f"  branch {condition} {yes}({','.join(yes_args)}) "
                          f"{no}({','.join(no_args)})")

    def ret(self, values):
        self.lines.append(f"  ret({','.join(values)})")

    def text(self):
        return "\n".join(self.lines + ["end"]) + "\n"
