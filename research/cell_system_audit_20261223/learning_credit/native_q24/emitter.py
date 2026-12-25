"""Exact existing Function text emitter; no input data or arithmetic is evaluated.
Original generator SHA256: 1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189
"""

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
