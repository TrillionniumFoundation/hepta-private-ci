"""Author primitive HIA Core v9. This file performs no HIA admission or execution.

The generated functions are the fixed 2x2/4x2 multiplier and signed input
normalizer needed by the independently reviewed six-limb Gram reference.
This is a component qualification candidate, not the complete Gram loop.
"""
import json
from pathlib import Path


class Block:
    def __init__(self, name, parameters):
        self.name = name
        self.params = [{"name": name + "_" + key, "type": typ} for key, typ in parameters]
        self.v = {key: item["name"] for (key, _), item in zip(parameters, self.params)}
        self.ops = []
        self.term = None

    def op(self, opcode, arguments, typ=None, attrs=None):
        name = self.name + "_v" + str(len(self.ops))
        self.ops.append({"op": opcode, "args": list(arguments),
                         "out": [] if typ is None else [{"name": name, "type": typ}],
                         "attrs": {} if attrs is None else attrs})
        return name if typ is not None else None

    def const(self, value, typ="usize"):
        return self.op("const", [], typ, {"value": value})

    def calc(self, action, a, b, typ="usize"):
        return self.op("int." + action + ".checked", [a, b], typ)

    def cmp(self, action, a, b):
        return self.op("compare." + action, [a, b], "bool")

    def edge(self, target, *args):
        return {"target": target, "args": list(args)}

    def jump(self, target, *args):
        self.term = {"op": "jump", **self.edge(target, *args)}

    def branch(self, condition, yes, yes_args, no, no_args=()):
        self.term = {"op": "branch", "cond": condition,
                     "then": self.edge(yes, *yes_args), "else": self.edge(no, *no_args)}

    def ret(self, code):
        self.term = {"op": "ret", "values": [self.const(code, "u32")]}

    def offset(self, word):
        return self.calc("mul", word, self.const(8))

    def load(self, buffer, word):
        return self.op("buffer.load.u64.le", [buffer, self.offset(word)], "u64")

    def store(self, buffer, word, value):
        self.op("buffer.store.u64.le", [buffer, self.offset(word), value])

    def document(self):
        assert self.term is not None
        return {"id": self.name, "params": self.params, "ops": self.ops, "term": self.term}


def multiply_function():
    blocks = []
    base = [("x", "readbuf"), ("y", "mutbuf"), ("w", "usize")]

    def block(name, extra=()):
        item = Block(name, base + list(extra)); blocks.append(item); return item

    b = block("entry"); x, y, w = (b.v[k] for k in ("x", "y", "w"))
    is2 = b.cmp("eq", w, b.const(2)); is4 = b.cmp("eq", w, b.const(4))
    valid = b.op("bool.or", [is2, is4], "bool")
    b.branch(valid, "lengths", (x, y, w), "bad_width")

    b = block("lengths"); x, y, w = (b.v[k] for k in ("x", "y", "w"))
    n = b.calc("add", w, b.const(2)); required = b.offset(n)
    lx = b.op("buffer.len", [x], "usize"); ly = b.op("buffer.len", [y], "usize")
    valid = b.op("bool.and", [b.cmp("eq", lx, required), b.cmp("eq", ly, required)], "bool")
    b.branch(valid, "validate", (x, y, w, n, b.const(0)), "bad_length")

    b = block("validate", [("n", "usize"), ("q", "usize")])
    x, y, w, n, q = (b.v[k] for k in ("x", "y", "w", "n", "q"))
    b.branch(b.cmp("lt", q, n), "validate_digit", (x, y, w, n, q),
             "zero_test", (x, y, w, n, b.const(0)))

    b = block("validate_digit", [("n", "usize"), ("q", "usize")])
    x, y, w, n, q = (b.v[k] for k in ("x", "y", "w", "n", "q"))
    digit = b.load(x, q)
    b.branch(b.cmp("lt", digit, b.const(1 << 31, "u64")), "validate",
             (x, y, w, n, b.calc("add", q, b.const(1))), "bad_digit")

    b = block("zero_test", [("n", "usize"), ("q", "usize")])
    x, y, w, n, q = (b.v[k] for k in ("x", "y", "w", "n", "q"))
    b.branch(b.cmp("lt", q, n), "zero_write", (x, y, w, n, q),
             "outer", (x, y, w, b.const(0)))

    b = block("zero_write", [("n", "usize"), ("q", "usize")])
    x, y, w, n, q = (b.v[k] for k in ("x", "y", "w", "n", "q"))
    b.store(y, q, b.const(0, "u64"))
    b.jump("zero_test", x, y, w, n, b.calc("add", q, b.const(1)))

    b = block("outer", [("i", "usize")])
    x, y, w, i = (b.v[k] for k in ("x", "y", "w", "i"))
    b.branch(b.cmp("lt", i, w), "inner",
             (x, y, w, i, b.const(0), b.const(0, "u64")), "success")

    b = block("inner", [("i", "usize"), ("j", "usize"), ("carry", "u64")])
    x, y, w, i, j, carry = (b.v[k] for k in ("x", "y", "w", "i", "j", "carry"))
    b.branch(b.cmp("lt", j, b.const(2)), "step", (x, y, w, i, j, carry),
             "row_end", (x, y, w, i, carry))

    b = block("step", [("i", "usize"), ("j", "usize"), ("carry", "u64")])
    x, y, w, i, j, carry = (b.v[k] for k in ("x", "y", "w", "i", "j", "carry"))
    left = b.load(x, i); right = b.load(x, b.calc("add", w, j))
    out_index = b.calc("add", i, j); old = b.load(y, out_index)
    product = b.calc("mul", left, right, "u64")
    partial = b.calc("add", product, old, "u64")
    value = b.calc("add", partial, carry, "u64")
    low = b.op("bit.and", [value, b.const((1 << 31) - 1, "u64")], "u64")
    high = b.calc("shr", value, b.const(31, "u64"), "u64")
    b.store(y, out_index, low)
    b.jump("inner", x, y, w, i, b.calc("add", j, b.const(1)), high)

    b = block("row_end", [("i", "usize"), ("carry", "u64")])
    x, y, w, i, carry = (b.v[k] for k in ("x", "y", "w", "i", "carry"))
    target = b.calc("add", i, b.const(2)); old = b.load(y, target)
    valid = b.op("bool.and", [b.cmp("eq", old, b.const(0, "u64")),
                              b.cmp("lt", carry, b.const(1 << 31, "u64"))], "bool")
    b.branch(valid, "row_commit", (x, y, w, i, carry), "bad_invariant")

    b = block("row_commit", [("i", "usize"), ("carry", "u64")])
    x, y, w, i, carry = (b.v[k] for k in ("x", "y", "w", "i", "carry"))
    b.store(y, b.calc("add", i, b.const(2)), carry)
    b.jump("outer", x, y, w, b.calc("add", i, b.const(1)))

    for name, code in [("success", 0), ("bad_width", 1), ("bad_length", 2),
                       ("bad_digit", 3), ("bad_invariant", 4)]:
        b = Block(name, []); blocks.append(b); b.ret(code)
    return {"name": "pft_mul31", "params": blocks[0].params, "returns": ["u32"],
            "effects": ["read", "write", "trap"], "entry": "entry",
            "blocks": [item.document() for item in blocks]}


def normalize_function():
    blocks = []
    b = Block("entry", [("x", "readbuf"), ("y", "mutbuf")]); blocks.append(b)
    x, y = b.v["x"], b.v["y"]
    lx = b.op("buffer.len", [x], "usize"); ly = b.op("buffer.len", [y], "usize")
    valid = b.op("bool.and", [b.cmp("eq", lx, b.const(8)), b.cmp("eq", ly, b.const(16))], "bool")
    b.branch(valid, "range", (x, y), "bad_length")

    b = Block("range", [("x", "readbuf"), ("y", "mutbuf")]); blocks.append(b)
    x, y = b.v["x"], b.v["y"]
    z = b.op("int.cast", [b.load(x, b.const(0))], "i64", {"mode": "wrap"})
    valid = b.op("bool.and", [b.cmp("gt", z, b.const(-(1 << 62), "i64")),
                              b.cmp("lt", z, b.const(1 << 62, "i64"))], "bool")
    b.branch(valid, "sign", (y, z), "bad_range")

    b = Block("sign", [("y", "mutbuf"), ("z", "i64")]); blocks.append(b)
    y, z = b.v["y"], b.v["z"]
    b.branch(b.cmp("lt", z, b.const(0, "i64")), "negative", (y, z), "nonnegative", (y, z))

    b = Block("negative", [("y", "mutbuf"), ("z", "i64")]); blocks.append(b)
    y, z = b.v["y"], b.v["z"]
    magnitude = b.op("int.cast", [b.op("int.neg.checked", [z], "i64")], "u64", {"mode": "checked"})
    sign = b.op("int.cast", [b.const(-1, "i64")], "u64", {"mode": "wrap"})
    b.jump("write", y, magnitude, sign)

    b = Block("nonnegative", [("y", "mutbuf"), ("z", "i64")]); blocks.append(b)
    y, z = b.v["y"], b.v["z"]
    magnitude = b.op("int.cast", [z], "u64", {"mode": "checked"})
    sign = b.op("select", [b.cmp("eq", z, b.const(0, "i64")),
                           b.const(0, "u64"), b.const(1, "u64")], "u64")
    b.jump("write", y, magnitude, sign)

    b = Block("write", [("y", "mutbuf"), ("magnitude", "u64"), ("sign", "u64")]); blocks.append(b)
    b.store(b.v["y"], b.const(0), b.v["magnitude"])
    b.store(b.v["y"], b.const(1), b.v["sign"]); b.ret(0)
    for name, code in [("bad_length", 1), ("bad_range", 2)]:
        b = Block(name, []); blocks.append(b); b.ret(code)
    return {"name": "pft_sign_abs62", "params": blocks[0].params, "returns": ["u32"],
            "effects": ["read", "write", "trap"], "entry": "entry",
            "blocks": [item.document() for item in blocks]}


def document():
    return {"schema": "hepta.hia.program.v9", "module": "pft_limb31_primitives_v1",
            "functions": [multiply_function(), normalize_function()]}


if __name__ == "__main__":
    destination = Path(__file__).with_name("limb31_primitives.core.json")
    raw = (json.dumps(document(), sort_keys=True, separators=(",", ":")) + "\n").encode()
    if destination.exists():
        assert destination.read_bytes() == raw, "source generation differs from existing file"
    else:
        destination.write_bytes(raw)
    print(json.dumps({"path": str(destination), "bytes": len(raw),
                      "hia_compiler_invoked": False, "native_code_executed": False}))
