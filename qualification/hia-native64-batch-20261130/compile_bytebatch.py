"""Fixed 64x12 Q24 affine batch using the actual f33 borrowed-byte Core ABI.

The only memory load/store primitives are u8. These helpers explicitly assemble
little-endian i64 words; no typed SIMD or i64 memory operation is invented.
One immutable program accepts separately owned weight/bias/feature/output bytes.
"""
from compile_native64 import M, Q

D, K, MAX_BATCH, EXTENT = 64, 12, 64, 65536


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


def read_i64():
    b = Block("read_entry", [("source", "readbuf"), ("at", "usize")])
    value = b.const(0, "u64")
    for offset in range(8):
        index = b.op("int.add.checked", [b.v["at"], b.const(offset)], "usize")
        byte = b.op("buffer.load", [b.v["source"], index], "u8")
        word = b.op("int.cast", [byte], "u64", mode="wrap")
        shifted = b.op("int.shl.checked", [word, b.const(8 * offset, "u64")], "u64")
        value = b.op("bit.or", [value, shifted], "u64")
    signed = b.op("int.cast", [value], "i64", mode="wrap")
    b.ret(signed)
    return function("read_i64", ["i64"], ["read", "trap"], [b])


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


def bounded(b, value, low=-M, high=M):
    lower = b.op("compare.ge", [value, b.const(low, "i64")], "bool")
    upper = b.op("compare.le", [value, b.const(high, "i64")], "bool")
    return b.op("bool.and", [lower, upper], "bool")


def conjunction(b, checks):
    result = checks[0]
    for value in checks[1:]:
        result = b.op("bool.and", [result, value], "bool")
    return result


def evaluate_batch():
    buffers = [("weights", "readbuf"), ("bias", "readbuf"),
               ("features", "readbuf"), ("output", "mutbuf")]
    carried = buffers + [("total", "usize"), ("at", "usize")]
    inner_fields = carried + [("wbase", "usize"), ("xbase", "usize"),
                              ("column", "usize"), ("acc", "i64")]
    entry = Block("entry", buffers + [("count", "usize")])
    count = entry.v["count"]
    feature_bytes = entry.op("int.mul.checked", [count, entry.const(D * 8)], "usize")
    output_bytes = entry.op("int.mul.checked", [count, entry.const(K * 8)], "usize")
    checks = [entry.op("compare.ge", [count, entry.const(1)], "bool"),
              entry.op("compare.le", [count, entry.const(MAX_BATCH)], "bool")]
    for name, size in [("weights", entry.const(K * D * 8)),
                       ("bias", entry.const(K * 8)),
                       ("features", feature_bytes), ("output", output_bytes)]:
        length = entry.op("buffer.len", [entry.v[name]], "usize")
        checks.append(entry.op("compare.eq", [length, size], "bool"))
    total = entry.op("int.mul.checked", [count, entry.const(K)], "usize")
    entry.branch(conjunction(entry, checks), "outer",
                 entry.values(buffers) + [total, entry.const(0)])

    outer = Block("outer", carried)
    more = outer.op("compare.lt", [outer.v["at"], outer.v["total"]], "bool")
    outer.branch(more, "start_row", outer.values(carried), "done", ())

    start = Block("start_row", carried)
    row = start.op("int.rem.checked", [start.v["at"], start.const(K)], "usize")
    sample = start.op("int.div.checked", [start.v["at"], start.const(K)], "usize")
    wbase = start.op("int.mul.checked", [row, start.const(D * 8)], "usize")
    xbase = start.op("int.mul.checked", [sample, start.const(D * 8)], "usize")
    boff = start.op("int.mul.checked", [row, start.const(8)], "usize")
    bias = start.op("call", [start.v["bias"], boff], "i64", function="read_i64")
    bias_ok = bounded(start, bias)
    acc = start.op("int.mul.checked", [bias, start.const(Q, "i64")], "i64")
    start.branch(bias_ok, "inner", start.values(carried) + [wbase, xbase, start.const(0), acc])

    inner = Block("inner", inner_fields)
    more = inner.op("compare.lt", [inner.v["column"], inner.const(D)], "bool")
    inner.branch(more, "product", inner.values(inner_fields),
                 "finish", inner.values(carried) + [inner.v["acc"]])

    product = Block("product", inner_fields)
    off = product.op("int.mul.checked", [product.v["column"], product.const(8)], "usize")
    wi = product.op("int.add.checked", [product.v["wbase"], off], "usize")
    xi = product.op("int.add.checked", [product.v["xbase"], off], "usize")
    weight = product.op("call", [product.v["weights"], wi], "i64", function="read_i64")
    feature = product.op("call", [product.v["features"], xi], "i64", function="read_i64")
    ok = conjunction(product, [bounded(product, weight), bounded(product, feature)])
    term = product.op("int.mul.checked", [weight, feature], "i64")
    acc = product.op("int.add.checked", [product.v["acc"], term], "i64")
    column = product.op("int.add.checked", [product.v["column"], product.const(1)], "usize")
    product.branch(ok, "inner", product.values(carried) +
                   [product.v["wbase"], product.v["xbase"], column, acc])

    finish = Block("finish", carried + [("acc", "i64")])
    score = finish.op("int.div.checked", [finish.v["acc"], finish.const(Q, "i64")], "i64")
    row = finish.op("int.rem.checked", [finish.v["at"], finish.const(K)], "usize")
    uncertainty = finish.op("compare.eq", [row, finish.const(K - 1)], "bool")
    low = finish.op("select", [uncertainty, finish.const(0, "i64"), finish.const(-M, "i64")], "i64")
    in_low = finish.op("compare.ge", [score, low], "bool")
    in_high = finish.op("compare.le", [score, finish.const(M, "i64")], "bool")
    finish.branch(finish.op("bool.and", [in_low, in_high], "bool"),
                  "write", finish.values(carried) + [score])

    write = Block("write", carried + [("score", "i64")])
    offset = write.op("int.mul.checked", [write.v["at"], write.const(8)], "usize")
    write.op("call", [write.v["output"], offset, write.v["score"]], function="store_i64")
    at = write.op("int.add.checked", [write.v["at"], write.const(1)], "usize")
    write.jump("outer", write.values(buffers) + [write.v["total"], at])

    done = Block("done")
    done.ret(done.const(0, "u32"))
    refused = Block("refuse")
    refused.term = {"op": "trap", "code": "bounds"}
    return function("evaluate_batch", ["u32"], ["read", "write", "trap"],
                    [entry, outer, start, inner, product, finish, write, done, refused])


def program():
    # Explicit buffer exports are supplied to the compiler separately. An
    # "exports" scalar contract must not be added to this document.
    return {"schema": "hepta.hia.program.v8", "module": "native64_q24_borrowed_batch",
            "functions": [read_i64(), store_i64(), evaluate_batch()]}
