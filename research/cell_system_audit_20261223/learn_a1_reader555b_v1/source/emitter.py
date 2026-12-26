"""Text-only HIA v9 emitter for A1. No reference arithmetic or native calls."""
import json

class Function:
    def __init__(self, name, types, returns):
        self.next = 0
        self.lines = []
        self.constants = {}
        params = self.values(types)
        self.lines.append(
            f"fn {name}({self.declarations(params)}) -> ({returns}) "
            "effects(read,write,trap) entry(b0)"
        )
        self.lines.append(f"block b0({self.declarations(params)})")
        self.args = [name for name, _ in params]
        self.instruction_count = 0
        self.block_count = 1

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
        params = self.values(types)
        self.lines.append(f"block {name}({self.declarations(params)})")
        self.constants = {}
        self.block_count += 1
        return [name for name, _ in params]

    def op(self, kind, expression):
        value = self.values([kind])[0][0]
        self.lines.append(f"  {value}:{kind} = {expression}")
        self.instruction_count += 1
        return value

    def const(self, value, kind="u64"):
        key = (value, kind)
        if key not in self.constants:
            self.constants[key] = self.op(kind, f"const() {json.dumps({'value': value}, separators=(',', ':'))}")
        return self.constants[key]

    def cast(self, value, kind, mode="wrap"):
        return self.op(kind, f'int.cast({value}) {{"mode":"{mode}"}}')

    def calc(self, operation, *values, kind="i64"):
        return self.op(kind, f"{operation}({','.join(values)})")

    def compare(self, comparison, left, right):
        return self.op("bool", f"compare.{comparison}({left},{right})")

    def conjunction(self, conditions):
        items = list(conditions)
        if not items:
            raise ValueError("empty conjunction")
        answer = items[0]
        for item in items[1:]:
            answer = self.op("bool", f"bool.and({answer},{item})")
        return answer

    def select(self, condition, yes, no, kind="i64"):
        return self.op(kind, f"select({condition},{yes},{no})")

    def call(self, function, *values, kind="i64"):
        return self.op(kind, f'call({",".join(values)}) {{"function":"{function}"}}')

    def load_word(self, source, word_index):
        offset = self.calc("int.mul.checked", word_index, self.const(8), kind="u64")
        return self.op("u64", f"buffer.load.u64.le({source},{self.cast(offset, 'usize')})")

    def load_int(self, source, word_index):
        return self.cast(self.load_word(source, word_index), "i64")

    def store_word(self, output, word_index, word):
        offset = self.cast(self.const(word_index * 8), "usize")
        self.lines.append(f"  _ = buffer.store.u64.le({output},{offset},{word})")
        self.instruction_count += 1

    def branch(self, condition, yes, yes_args, no, no_args):
        self.lines.append(f"  branch {condition} {yes}({','.join(yes_args)}) {no}({','.join(no_args)})")

    def jump(self, block, arguments):
        self.lines.append(f"  jump {block}({','.join(arguments)})")

    def ret(self, value):
        self.lines.append(f"  ret({value})")

    def finish(self):
        if self.next > 2048 or self.block_count > 256:
            raise ValueError("B3 per-function static limit exceeded")
        return "\n".join(self.lines + ["end"])

def render_module(functions, module):
    if len(functions) > 128 or sum(f.instruction_count for f in functions) > 8192:
        raise ValueError("B3 total function/instruction limit exceeded")
    if sum(f.block_count for f in functions) > 1536:
        raise ValueError("B3 total block limit exceeded")
    text = "hia-asm.v1 hepta.hia.program.v9 " + module + "\n"
    text += "\n".join(f.finish() for f in functions) + "\n"
    if len(text.encode()) > 1048576:
        raise ValueError("B3 text capacity exceeded")
    return text

def rounding_function():
    """Every caller proves |n| <= 2**48 and a positive denominator."""
    f = Function("rne", ["i64", "i64"], "i64")
    n, d = f.args
    zero, one, two = (f.const(x, "i64") for x in (0, 1, 2))
    negative = f.compare("lt", n, zero)
    magnitude = f.select(negative, f.calc("int.neg.checked", n), n)
    quotient = f.calc("int.div.checked", magnitude, d)
    remainder = f.calc("int.rem.checked", magnitude, d)
    twice = f.calc("int.mul.checked", remainder, two)
    odd = f.compare("eq", f.calc("bit.and", quotient, one), one)
    tie = f.op("bool", f"bool.and({f.compare('eq', twice, d)},{odd})")
    up = f.op("bool", f"bool.or({f.compare('gt', twice, d)},{tie})")
    rounded = f.calc("int.add.checked", quotient, f.select(up, one, zero))
    f.ret(f.select(negative, f.calc("int.neg.checked", rounded), rounded))
    return f

def range_function():
    f = Function("range_ok", ["readbuf", "u64", "u64", "i64", "i64"], "u64")
    source, start, count, lower, upper = f.args
    f.jump("b1", [source, start, count, lower, upper, f.const(0)])
    source, start, count, lower, upper, index = f.block(
        "b1", ["readbuf", "u64", "u64", "i64", "i64", "u64"]
    )
    f.branch(f.compare("lt", index, count), "b2",
             [source, start, count, lower, upper, index], "b3", [])
    source, start, count, lower, upper, index = f.block(
        "b2", ["readbuf", "u64", "u64", "i64", "i64", "u64"]
    )
    position = f.calc("int.add.checked", start, index, kind="u64")
    value = f.load_int(source, position)
    good = f.conjunction([f.compare("ge", value, lower), f.compare("le", value, upper)])
    following = f.calc("int.add.checked", index, f.const(1), kind="u64")
    f.branch(good, "b1", [source, start, count, lower, upper, following], "b4", [])
    f.block("b3", []); f.ret(f.const(1))
    f.block("b4", []); f.ret(f.const(0))
    return f

def digest_nonzero(f, source, first_word):
    value = f.load_word(source, f.const(first_word))
    for index in range(first_word + 1, first_word + 4):
        value = f.calc("bit.or", value, f.load_word(source, f.const(index)), kind="u64")
    return f.compare("ne", value, f.const(0))

def header_conditions(f, source, magic, role):
    from wire import N, D, P
    constants = (int.from_bytes(magic, "little"), 1, role, N, D, P, 24, 1)
    tests = [f.compare("eq", f.load_word(source, f.const(i)), f.const(v))
             for i, v in enumerate(constants)]
    tests += [digest_nonzero(f, source, i) for i in (8, 12, 16, 20)]
    return tests

def entry_prefix(source_bytes, output_bytes):
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    source, output, workspace = f.args
    source_length = f.cast(f.op("usize", f"buffer.len({source})"), "u64")
    output_length = f.cast(f.op("usize", f"buffer.len({output})"), "u64")
    work_length = f.cast(f.op("usize", f"buffer.len({workspace})"), "u64")
    valid_lengths = f.conjunction([
        f.compare("eq", source_length, f.const(source_bytes)),
        f.compare("eq", work_length, f.const(0)),
    ])
    f.branch(valid_lengths, "b1", [source, output, workspace, output_length], "b_invalid", [])
    source, output, workspace, output_length = f.block(
        "b1", ["readbuf", "mutbuf", "mutbuf", "u64"]
    )
    f.branch(f.compare("ge", output_length, f.const(output_bytes)),
             "b2", [source, output, workspace], "b_capacity", [])
    source, output, workspace = f.block("b2", ["readbuf", "mutbuf", "mutbuf"])
    valid = f.compare("eq", f.call("input_ok", source, kind="u64"), f.const(1))
    f.branch(valid, "b3", [source, output, workspace], "b_invalid", [])
    source, output, workspace = f.block("b3", ["readbuf", "mutbuf", "mutbuf"])
    return f, source, output

def entry_finish(f, source, output, output_magic, values, output_bytes):
    # Compute all scalar output values before the first store.
    headers = [f.const(int.from_bytes(output_magic, "little"))]
    headers += [f.load_word(source, f.const(i)) for i in range(1, 24)]
    words = headers + [f.cast(value, "u64") for value in values]
    for index, word in enumerate(words):
        f.store_word(output, index, word)
    f.ret(f.cast(f.const(output_bytes), "u32"))
    f.block("b_invalid", []); f.ret(f.cast(f.const(0xffffffff), "u32"))
    f.block("b_capacity", []); f.ret(f.cast(f.const(0xfffffffe), "u32"))
    return f
