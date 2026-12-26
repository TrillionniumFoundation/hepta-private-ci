"""Text-only Core emitter derived from pinned A1; the RNE caller bound changes."""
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
    """Every caller proves |n| < 2**49, 0 < d <= Q; no i64-min negation."""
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
