"""Core builders and little-endian output helper reused from pinned #7729.
Source 278043effcdef6e38662b4fe0669f82350910c64, compile_bytebatch.py.
No typed memory operation is assumed: the actual f33 ABI exposes u8 stores.
"""
class Block:
    def __init__(self, name, fields=()):
        self.name, self.ops = name, []
        self.params = [{"name": name + "_" + n, "type": t} for n, t in fields]
        self.v = {n: p["name"] for (n, _), p in zip(fields, self.params)}
        self.term = None

    def op(self, op, args=(), typ=None, **attrs):
        name = self.name + "_v" + str(len(self.ops))
        self.ops.append({"op": op, "args": list(args),
                         "out": [] if typ is None else [{"name": name, "type": typ}],
                         "attrs": attrs})
        return name if typ is not None else None

    def const(self, value, typ="usize"):
        return self.op("const", typ=typ, value=value)

    def values(self, fields):
        return [self.v[n] for n, _ in fields]

    def jump(self, target, args=()):
        self.term = {"op": "jump", "target": target, "args": list(args)}

    def branch(self, condition, yes, yes_args, no="refuse", no_args=()):
        self.term = {"op": "branch", "cond": condition,
                     "then": {"target": yes, "args": list(yes_args)},
                     "else": {"target": no, "args": list(no_args)}}

    def ret(self, *values):
        self.term = {"op": "ret", "values": list(values)}

    def document(self):
        if self.term is None:
            raise ValueError("unterminated research block")
        return {"id": self.name, "params": self.params, "ops": self.ops, "term": self.term}


def function(name, returns, effects, blocks):
    return {"name": name, "params": blocks[0].params, "returns": returns,
            "effects": effects, "entry": blocks[0].name,
            "blocks": [b.document() for b in blocks]}


def store_i64():
    b = Block("store_entry", [("destination", "mutbuf"), ("at", "usize"), ("value", "i64")])
    word = b.op("int.cast", [b.v["value"]], "u64", mode="wrap")
    for offset in range(8):
        shifted = b.op("int.shr.checked", [word, b.const(8 * offset, "u64")], "u64")
        byte = b.op("int.cast", [shifted], "u8", mode="wrap")
        index = b.op("int.add.checked", [b.v["at"], b.const(offset)], "usize")
        b.op("buffer.store", [b.v["destination"], index, byte])
    b.ret()
    return function("store_i64", [], ["write", "trap"], [b])


def conjunction(b, checks):
    result = checks[0]
    for value in checks[1:]:
        result = b.op("bool.and", [result, value], "bool")
    return result



