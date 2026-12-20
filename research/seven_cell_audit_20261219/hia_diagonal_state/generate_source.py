"""Emit a fixed, reviewable HIA diagonal-state primitive; not a compiler."""

from pathlib import Path
import json


class Function:
    def __init__(self, name, types, returns):
        self.next = 0
        self.lines = []
        args = self.values(types)
        self.lines.append(
            f"fn {name}({self.declarations(args)}) -> ({returns}) "
            "effects(read,write,trap) entry(b0)"
        )
        self.lines.append(f"block b0({self.declarations(args)})")
        self.args = [name for name, _ in args]

    def values(self, types):
        result = []
        for kind in types:
            result.append((f"v{self.next}", kind))
            self.next += 1
        return result

    @staticmethod
    def declarations(values):
        return ",".join(f"{name}:{kind}" for name, kind in values)

    def block(self, name, types):
        values = self.values(types)
        self.lines.append(f"block {name}({self.declarations(values)})")
        return [name for name, _ in values]

    def op(self, kind, expression):
        value = self.values([kind])[0][0]
        self.lines.append(f"  {value}:{kind} = {expression}")
        return value

    def const(self, value):
        return self.op("u64", f'const() {{"value":{value}}}')

    def cast(self, value, kind="u64"):
        return self.op(kind, f'int.cast({value}) {{"mode":"wrap"}}')

    def calc(self, operation, *values):
        return self.op("u64", f"{operation}({','.join(values)})")

    def compare(self, operation, a, b):
        return self.op("bool", f"compare.{operation}({a},{b})")

    def both(self, *conditions):
        result = conditions[0]
        for condition in conditions[1:]:
            result = self.op("bool", f"bool.and({result},{condition})")
        return result

    def call(self, name, *values):
        return self.op("u64", f'call({",".join(values)}) {{"function":"{name}"}}')

    def branch(self, condition, yes, yes_args, no, no_args):
        self.lines.append(
            f"  branch {condition} {yes}({','.join(yes_args)}) "
            f"{no}({','.join(no_args)})"
        )

    def jump(self, name, values):
        self.lines.append(f"  jump {name}({','.join(values)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        return "\n".join(self.lines + ["end"])


BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
LOOP = BUFFERS + ["u64", "u64", "u64"]


def load_row(f, source, workspace, width, index):
    second = f.calc("int.add.checked", width, index)
    start = f.const(8)
    state = f.calc("int.add.checked", start, index)
    inputs = f.calc("int.add.checked", start, second)
    return (
        f.call("f1", source, index),
        f.call("f1", source, second),
        f.call("f2", workspace, state),
        f.call("f2", workspace, inputs),
    )


def entry():
    f = Function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    length = f.cast(f.op("usize", f"buffer.len({workspace})"))
    valid = f.compare("ge", length, f.const(16))
    f.branch(valid, "b1", f.args, "b99", f.args)
    source, output, workspace = f.block("b1", BUFFERS)
    mode = f.call("f7", workspace, f.const(0))
    width = f.call("f7", workspace, f.const(1))
    valid = f.both(
        f.compare("le", mode, f.const(1)),
        f.compare("ge", width, f.const(1)),
        f.compare("le", width, f.const(1024)),
    )
    buffers = [source, output, workspace]
    f.branch(valid, "b2", buffers + [mode, width], "b99", buffers)
    source, output, workspace, mode, width = f.block("b2", BUFFERS + ["u64", "u64"])
    source_size = f.calc("int.mul.checked", width, f.const(4))
    output_size = f.calc("int.mul.checked", width, f.const(2))
    workspace_size = f.calc("int.add.checked", source_size, f.const(16))
    conditions = []
    for buf, expected in (
        (source, source_size),
        (output, output_size),
        (workspace, workspace_size),
    ):
        actual = f.cast(f.op("usize", f"buffer.len({buf})"))
        conditions.append(f.compare("eq", actual, expected))
    valid = f.both(*conditions)
    zero = f.const(0)
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [mode, width, zero], "b99", buffers)
    source, output, workspace, mode, width, index = f.block("b3", LOOP)
    done = f.compare("ge", index, width)
    zero = f.const(0)
    args = [source, output, workspace, mode, width]
    f.branch(done, "b5", args + [zero], "b4", args + [index])
    source, output, workspace, mode, width, index = f.block("b4", LOOP)
    values = load_row(f, source, workspace, width, index)
    valid = f.both(
        *[
            f.compare("le", f.call("f3", value), f.const(bound))
            for value, bound in zip(values, (4095, 4096, 4096, 4096))
        ]
    )
    next_index = f.calc("int.add.checked", index, f.const(1))
    buffers = [source, output, workspace]
    f.branch(valid, "b3", buffers + [mode, width, next_index], "b99", buffers)
    source, output, workspace, mode, width, index = f.block("b5", LOOP)
    done = f.compare("ge", index, width)
    args = [source, output, workspace, mode, width, index]
    f.branch(done, "b9", [output], "b6", args)
    source, output, workspace, mode, width, index = f.block("b6", LOOP)
    reset = f.compare("eq", mode, f.const(1))
    args = [source, output, workspace, mode, width, index]
    f.branch(reset, "b7", args, "b8", args)
    source, output, workspace, mode, width, index = f.block("b7", LOOP)
    f.call("f6", output, index, f.const(0))
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, mode, width, next_index])
    source, output, workspace, mode, width, index = f.block("b8", LOOP)
    a, b, state, inputs = load_row(f, source, workspace, width, index)
    total = f.call("f4", f.const(1 << 40), a, state)
    total = f.call("f4", total, b, inputs)
    rounded = f.call("f5", total)
    f.call("f6", output, index, rounded)
    next_index = f.calc("int.add.checked", index, f.const(1))
    f.jump("b5", [source, output, workspace, mode, width, next_index])
    output, = f.block("b9", ["mutbuf"])
    f.ret(f.cast(f.op("usize", f"buffer.len({output})"), "u32"))
    f.block("b99", BUFFERS)
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()


def read_short(name, kind):
    f = Function(name, [kind, "u64"], "u64")
    buf, index = f.args
    offset = f.calc("int.mul.checked", index, f.const(2))
    address = f.cast(offset, "usize")
    low = f.cast(f.op("u8", f"buffer.load({buf},{address})"))
    address = f.cast(f.calc("int.add.checked", offset, f.const(1)), "usize")
    high = f.cast(f.op("u8", f"buffer.load({buf},{address})"))
    f.ret(f.calc("int.add.checked", low, f.calc("int.mul.checked", high, f.const(256))))
    return f.finish()


def absolute():
    f = Function("f3", ["u64"], "u64")
    raw, = f.args
    negative = f.compare("ge", raw, f.const(32768))
    magnitude = f.calc("int.sub.checked", f.const(65536), raw)
    f.ret(f.op("u64", f"select({negative},{magnitude},{raw})"))
    return f.finish()


def accumulate():
    f = Function("f4", ["u64", "u64", "u64"], "u64")
    accumulator, a, b = f.args
    product = f.calc("int.mul.checked", f.call("f3", a), f.call("f3", b))
    sign = f.const(32768)
    first = f.both(f.compare("ge", a, sign), f.compare("lt", b, sign))
    second = f.both(f.compare("lt", a, sign), f.compare("ge", b, sign))
    negative = f.op("bool", f"bool.or({first},{second})")
    lower = f.calc("int.sub.checked", accumulator, product)
    upper = f.calc("int.add.checked", accumulator, product)
    f.ret(f.op("u64", f"select({negative},{lower},{upper})"))
    return f.finish()


def round_clip():
    f = Function("f5", ["u64"], "u64")
    total, = f.args
    rounded = f.calc(
        "int.shr.checked",
        f.calc("int.add.checked", total, f.const(2048)),
        f.const(12),
    )
    lower, upper = f.const((1 << 28) - 4096), f.const((1 << 28) + 4096)
    below = f.compare("lt", rounded, lower)
    clipped = f.op("u64", f"select({below},{lower},{rounded})")
    above = f.compare("gt", clipped, upper)
    clipped = f.op("u64", f"select({above},{upper},{clipped})")
    shifted = f.calc(
        "int.add.checked", f.calc("int.sub.checked", clipped, lower), f.const(61440)
    )
    f.ret(f.calc("bit.and", shifted, f.const(65535)))
    return f.finish()


def store_short():
    f = Function("f6", ["mutbuf", "u64", "u64"], "u64")
    buf, index, raw = f.args
    offset = f.calc("int.mul.checked", index, f.const(2))
    low = f.cast(f.calc("bit.and", raw, f.const(255)), "u8")
    high = f.cast(f.calc("int.shr.checked", raw, f.const(8)), "u8")
    address = f.cast(offset, "usize")
    f.lines.append(f"  _ = buffer.store({buf},{address},{low})")
    address = f.cast(f.calc("int.add.checked", offset, f.const(1)), "usize")
    f.lines.append(f"  _ = buffer.store({buf},{address},{high})")
    f.ret(raw)
    return f.finish()


def read_word():
    f = Function("f7", ["mutbuf", "u64"], "u64")
    buf, index = f.args
    offset = f.cast(f.calc("int.mul.checked", index, f.const(8)), "usize")
    f.ret(f.op("u64", f"buffer.load.u64.le({buf},{offset})"))
    return f.finish()


def main():
    name = "temporal_diag_q12_step"
    functions = [
        entry(),
        read_short("f1", "readbuf"),
        read_short("f2", "mutbuf"),
        absolute(),
        accumulate(),
        round_clip(),
        store_short(),
        read_word(),
    ]
    raw = f"hia-asm.v1 hepta.hia.program.v9 {name}\n" + "\n".join(functions) + "\n"
    target = Path(__file__).with_name(name + ".hepta")
    with target.open("x", encoding="utf-8") as stream:
        stream.write(raw)
    print(
        json.dumps(
            {
                "source": str(target),
                "lines": len(raw.splitlines()),
                "functions": len(functions),
            }
        )
    )


if __name__ == "__main__":
    main()
